package zw.farmhandy.plantdoctor.data

import androidx.room.*

@Entity(tableName = "observations", foreignKeys=[ForeignKey(entity=FarmField::class,parentColumns=["id"],childColumns=["fieldId"],onDelete=ForeignKey.SET_NULL)], indices=[Index("fieldId")])
data class Observation(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val crop: String,
    val signs: String,
    val createdAt: Long = System.currentTimeMillis(),
    val fieldId: String? = null
)
@Dao
interface ObservationDao {
    @Insert suspend fun insert(observation: Observation)
    @Query("SELECT * FROM observations ORDER BY createdAt DESC, id DESC LIMIT 200")
    suspend fun recent(): List<Observation>
    @Query("SELECT * FROM observations WHERE fieldId=:id ORDER BY createdAt DESC,id DESC LIMIT 200")
    suspend fun forField(id:String):List<Observation>
    @Query("DELETE FROM observations") suspend fun clear()
}
@Database(entities = [Observation::class,FarmProfile::class,FarmField::class,FarmActivity::class,SyncBinding::class,SyncShadow::class,SyncOutbox::class], version = 3, exportSchema = false)
abstract class FarmDatabase : RoomDatabase() {
    abstract fun observations(): ObservationDao
    abstract fun farms(): FarmDao
    abstract fun sync(): SyncDao
}
