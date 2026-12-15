package zw.farmhandy.plantdoctor.sync

import androidx.room.withTransaction
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.currentCoroutineContext
import org.json.JSONArray
import org.json.JSONObject
import zw.farmhandy.plantdoctor.data.*
import zw.farmhandy.plantdoctor.domain.FarmRecordRules
import java.util.UUID

/** One explicit session at a time. Never advances the pull cursor using a push receipt. */
internal class FarmSync(private val db:FarmDatabase) {
    data class Result(val pushed:Int,val pulled:Int,val more:Boolean)
    private data class Record(val kind:String,val id:String,val payload:String)
    companion object { private val lock=Mutex() }
    private fun uuid(s:String)=UUID.fromString(s).toString().also{require(it==s)}
    private fun farm(v:FarmProfile)=Record("farm",v.id,JSONObject().put("name",v.name).put("location",v.location).toString())
    private fun field(v:FarmField)=Record("field",v.id,JSONObject().put("farm_id",v.farmId).put("name",v.name).put("area_ha",v.areaHa?:JSONObject.NULL).toString())
    private fun activity(v:FarmActivity)=Record("activity",v.id,JSONObject().put("field_id",v.fieldId).put("activity_kind",v.kind)
        .put("crop_id",v.cropId).put("event_date",v.eventDate).put("notes",v.notes).toString())
    // Normalize key order and numeric representation; compare only the declared schema.
    private fun canonical(kind:String,p:JSONObject):String=when(kind){
        "farm"->{require(p.keys().asSequence().toSet()==setOf("name","location"))
            farm(FarmProfile(name=FarmRecordRules.name(p.getString("name")),location=FarmRecordRules.location(p.getString("location")))).payload}
        "field"->{require(p.keys().asSequence().toSet()==setOf("farm_id","name","area_ha"))
            val area=if(p.isNull("area_ha"))null else p.getDouble("area_ha").also{require(it.isFinite() && it>0 && it<=1_000_000)}
            field(FarmField(farmId=uuid(p.getString("farm_id")),name=FarmRecordRules.name(p.getString("name")),areaHa=area)).payload}
        "activity"->{require(p.keys().asSequence().toSet()==setOf("field_id","activity_kind","crop_id","event_date","notes"))
            val k=p.getString("activity_kind").also{require(it in FarmRecordRules.kinds)}
            val c=p.getString("crop_id").also{require(it in FarmRecordRules.crops)}
            activity(FarmActivity(fieldId=uuid(p.getString("field_id")),kind=k,cropId=c,eventDate=FarmRecordRules.date(p.getString("event_date")),notes=FarmRecordRules.notes(p.getString("notes")))).payload}
        else->error("Unsupported record")
    }
    private suspend fun local(kind:String,id:String):Record?=when(kind){
        "farm"->db.farms().farm(id)?.let{farm(it)}
        "field"->db.farms().field(id)?.let{field(it)}
        "activity"->db.farms().activity(id)?.let{activity(it)}
        else->error("Unsupported record")
    }
    private suspend fun prepare():SyncOutbox?=db.withTransaction {
        val dao=db.sync()
        dao.pending()?.let{return@withTransaction it}
        // Keyset pages bound memory use; parents remain ahead of children.
        var dirty:Record?=null
        var previous:SyncShadow?=null
        for(kind in listOf("farm","field","activity")){
            var after=""
            while(true){
                val page=when(kind){
                    "farm"->db.farms().farmPage(after).map{farm(it)}
                    "field"->db.farms().fieldPage(after).map{field(it)}
                    else->db.farms().activityPage(after).map{activity(it)}
                }
                if(page.isEmpty())break
                for(record in page){
                    val shadow=dao.shadow(record.kind,record.id)
                    if(shadow?.payload!=record.payload){dirty=record;previous=shadow;break}
                }
                if(dirty!=null)break
                after=page.last().id
            }
            if(dirty!=null)break
        }
        val r=dirty ?: return@withTransaction null
        val old=previous
        if(r.kind=="activity" && old!=null)throw SyncConflict()
        val pending=SyncOutbox(mutationId=UUID.randomUUID().toString(),kind=r.kind,recordId=r.id,baseRevision=old?.revision?:0,payload=r.payload)
        dao.enqueue(pending);pending
    }
    private suspend fun send(http:SyncHttp,p:SyncOutbox) {
        val mutation=JSONObject().put("mutation_id",p.mutationId).put("record_id",p.recordId).put("kind",p.kind)
            .put("base_revision",p.baseRevision).put("payload",JSONObject(p.payload))
        val response=http.post("/v1/sync/push",JSONObject().put("changes",JSONArray().put(mutation)))
        val results=response.getJSONArray("results");require(results.length()==1)
        val receipt=results.getJSONObject(0)
        require(receipt.getString("mutation_id")==p.mutationId && receipt.getString("record_id")==p.recordId &&
            receipt.getString("kind")==p.kind && receipt.getLong("revision")==p.baseRevision+1)
        db.withTransaction{
            val dao=db.sync()
            check(dao.pending()==p)
            dao.remember(SyncShadow(p.kind,p.recordId,p.baseRevision+1,p.payload))
            check(dao.acknowledge(p.mutationId)==1)
        }
    }
    private suspend fun apply(kind:String,id:String,payload:String) {
        val p=JSONObject(payload);val d=db.farms()
        when(kind){
            "farm"->{val old=d.farm(id);val n=p.getString("name");val l=p.getString("location")
                if(old==null)d.insertFarm(FarmProfile(id=id,name=n,location=l))
                else check(d.updateFarm(old.copy(name=n,location=l,updatedAt=System.currentTimeMillis()))==1)}
            "field"->{val old=d.field(id);val parent=p.getString("farm_id");val n=p.getString("name");val ha=if(p.isNull("area_ha"))null else p.getDouble("area_ha")
                require(d.farm(parent)!=null)
                if(old==null)d.insertField(FarmField(id=id,farmId=parent,name=n,areaHa=ha))
                else {require(old.farmId==parent);check(d.updateField(old.copy(name=n,areaHa=ha,updatedAt=System.currentTimeMillis()))==1)}}
            "activity"->{require(d.activity(id)==null && d.field(p.getString("field_id"))!=null)
                d.insertActivity(FarmActivity(id=id,fieldId=p.getString("field_id"),kind=p.getString("activity_kind"),cropId=p.getString("crop_id"),eventDate=p.getString("event_date"),notes=p.getString("notes")))}
            else->error("Unsupported record")
        }
    }
    private suspend fun pull(http:SyncHttp):Pair<Int,Boolean> {
        val binding=db.sync().binding() ?: error("Not bound")
        val page=http.get("/v1/sync/pull?after=${binding.cursor}&limit=50")
        val changes=page.getJSONArray("changes");require(changes.length()<=50)
        val next=page.getLong("next_cursor");val ceiling=page.getLong("server_cursor");val more=page.getBoolean("has_more")
        require(ceiling>=next && more==(next<ceiling))
        db.withTransaction{
            val dao=db.sync()
            check(dao.binding()==binding && dao.pending()==null)
            var cursor=binding.cursor
            for(i in 0 until changes.length()){
                val c=changes.getJSONObject(i)
                require(c.getLong("cursor")==cursor+1);cursor++
                val kind=c.getString("kind");val id=uuid(c.getString("record_id"));val rev=c.getLong("revision")
                require(rev>0);val payload=canonical(kind,c.getJSONObject("payload"))
                val old=dao.shadow(kind,id)
                if(old!=null && rev<=old.revision){
                    if(rev==old.revision)require(payload==old.payload)
                    continue
                }
                require(rev==(old?.revision?:0)+1)
                val current=local(kind,id)
                if(current?.payload!=old?.payload)throw SyncConflict()
                apply(kind,id,payload)
                dao.remember(SyncShadow(kind,id,rev,payload))
            }
            require(cursor==next && (!more || changes.length()>0))
            check(dao.advance(binding.copy(cursor=cursor))==1)
        }
        return changes.length() to more
    }
    suspend fun run(endpointInput:String,token:String,allowFirstBinding:Boolean):Result=withContext(Dispatchers.IO){
        lock.withLock {
            val endpoint=SyncEndpoint.normalize(endpointInput)
            val existing=db.sync().binding()
            require(existing==null && allowFirstBinding || existing?.endpoint==endpoint)
            val http=SyncHttp(endpoint,token)
            val identity=http.get("/v1/account")
            val account=uuid(identity.getString("account_id"))
            db.withTransaction {
                val b=db.sync().binding()
                if(b==null){require(allowFirstBinding);db.sync().bind(SyncBinding(endpoint=endpoint,accountId=account))}
                else require(b.endpoint==endpoint && b.accountId==account)
            }
            var pushed=0;var pulled=0
            // Retry ambiguous previous writes before pulling changes.
            db.sync().pending()?.let{send(http,it);pushed++}
            // First catch up; dirty local records vs changed remote records stop here.
            for(i in 0 until 10){
                currentCoroutineContext().ensureActive()
                val (n,more)=pull(http);pulled+=n
                if(!more)break
                if(i==9)return@withLock Result(pushed,pulled,true)
            }
            while(pushed<50){
                currentCoroutineContext().ensureActive()
                val p=prepare() ?: break
                send(http,p);pushed++
            }
            // Pull acknowledgement snapshots and changes without skipping cursors.
            for(i in 0 until 10){
                currentCoroutineContext().ensureActive()
                val (n,more)=pull(http);pulled+=n
                if(!more)return@withLock Result(pushed,pulled,pushed>=50)
            }
            Result(pushed,pulled,true)
        }
    }
}
