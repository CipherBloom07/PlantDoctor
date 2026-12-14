package zw.farmhandy.plantdoctor.data

import androidx.room.*

@Entity(tableName = "observations")
data class Observation(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val crop: String,
    val signs: String,
    val createdAt: Long = System.currentTimeMillis()
)
@Dao
interface ObservationDao {
    @Insert suspend fun insert(observation: Observation)
    @Query("SELECT * FROM observations ORDER BY createdAt DESC, id DESC LIMIT 200")
    suspend fun recent(): List<Observation>
    @Query("DELETE FROM observations") suspend fun clear()
}
@Database(entities = [Observation::class], version = 1, exportSchema = false)
abstract class FarmDatabase : RoomDatabase() { abstract fun observations(): ObservationDao }
