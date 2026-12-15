package zw.farmhandy.plantdoctor.data

import androidx.room.*
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Entity(tableName="sync_binding")
data class SyncBinding(@PrimaryKey val slot:Int=1,val endpoint:String,val accountId:String,val cursor:Long=0)
@Entity(tableName="sync_shadow",primaryKeys=["kind","recordId"])
data class SyncShadow(val kind:String,val recordId:String,val revision:Long,val payload:String)
@Entity(tableName="sync_outbox")
data class SyncOutbox(@PrimaryKey val slot:Int=1,val mutationId:String,val kind:String,val recordId:String,val baseRevision:Long,val payload:String)
@Dao
interface SyncDao {
    @Query("SELECT * FROM sync_binding WHERE slot=1") suspend fun binding():SyncBinding?
    @Insert suspend fun bind(value:SyncBinding)
    @Update suspend fun advance(value:SyncBinding):Int
    @Query("SELECT * FROM sync_shadow WHERE kind=:kind AND recordId=:id") suspend fun shadow(kind:String,id:String):SyncShadow?
    @Query("SELECT * FROM sync_shadow") suspend fun shadows():List<SyncShadow>
    @Insert(onConflict=OnConflictStrategy.REPLACE) suspend fun remember(value:SyncShadow)
    @Query("SELECT * FROM sync_outbox WHERE slot=1") suspend fun pending():SyncOutbox?
    @Insert suspend fun enqueue(value:SyncOutbox)
    @Query("DELETE FROM sync_outbox WHERE slot=1 AND mutationId=:id") suspend fun acknowledge(id:String):Int
}
object SyncMigration {
    val FROM_2_TO_3=object:Migration(2,3) {
        override fun migrate(db:SupportSQLiteDatabase) {
            db.execSQL("CREATE TABLE IF NOT EXISTS sync_binding (slot INTEGER NOT NULL, endpoint TEXT NOT NULL, accountId TEXT NOT NULL, cursor INTEGER NOT NULL, PRIMARY KEY(slot))")
            db.execSQL("CREATE TABLE IF NOT EXISTS sync_shadow (kind TEXT NOT NULL, recordId TEXT NOT NULL, revision INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(kind,recordId))")
            db.execSQL("CREATE TABLE IF NOT EXISTS sync_outbox (slot INTEGER NOT NULL, mutationId TEXT NOT NULL, kind TEXT NOT NULL, recordId TEXT NOT NULL, baseRevision INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(slot))")
        }
    }
}
