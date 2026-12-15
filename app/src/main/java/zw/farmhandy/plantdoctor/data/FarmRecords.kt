package zw.farmhandy.plantdoctor.data

import androidx.room.*
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase
import java.util.UUID

@Entity(tableName="farms")
data class FarmProfile(
    @PrimaryKey val id:String=UUID.randomUUID().toString(),
    val name:String,
    val location:String,
    val createdAt:Long=System.currentTimeMillis(),
    val updatedAt:Long=createdAt
)
@Entity(tableName="farm_fields", foreignKeys=[ForeignKey(entity=FarmProfile::class,parentColumns=["id"],childColumns=["farmId"],onDelete=ForeignKey.RESTRICT)], indices=[Index("farmId")])
data class FarmField(
    @PrimaryKey val id:String=UUID.randomUUID().toString(),
    val farmId:String,
    val name:String,
    val areaHa:Double?,
    val createdAt:Long=System.currentTimeMillis(),
    val updatedAt:Long=createdAt
)
@Entity(tableName="farm_activities", foreignKeys=[ForeignKey(entity=FarmField::class,parentColumns=["id"],childColumns=["fieldId"],onDelete=ForeignKey.RESTRICT)], indices=[Index("fieldId")])
data class FarmActivity(
    @PrimaryKey val id:String=UUID.randomUUID().toString(),
    val fieldId:String,
    val kind:String,
    val cropId:String,
    val eventDate:String,
    val notes:String,
    val createdAt:Long=System.currentTimeMillis(),
    val updatedAt:Long=createdAt
)
data class FieldChoice(val fieldId:String,val fieldName:String,val farmName:String)
@Dao
interface FarmDao {
    @Insert suspend fun insertFarm(value:FarmProfile)
    @Update suspend fun updateFarm(value:FarmProfile):Int
    @Insert suspend fun insertField(value:FarmField)
    @Update suspend fun updateField(value:FarmField):Int
    @Insert suspend fun insertActivity(value:FarmActivity)
    @Query("SELECT * FROM farms WHERE id>:after ORDER BY id LIMIT 64") suspend fun farmPage(after:String):List<FarmProfile>
    @Query("SELECT * FROM farm_fields WHERE id>:after ORDER BY id LIMIT 64") suspend fun fieldPage(after:String):List<FarmField>
    @Query("SELECT * FROM farm_activities WHERE id>:after ORDER BY id LIMIT 64") suspend fun activityPage(after:String):List<FarmActivity>
    @Query("SELECT * FROM farm_activities WHERE id=:id") suspend fun activity(id:String):FarmActivity?
    @Query("SELECT * FROM farms ORDER BY name COLLATE NOCASE,id") suspend fun farms():List<FarmProfile>
    @Query("SELECT * FROM farms WHERE id=:id") suspend fun farm(id:String):FarmProfile?
    @Query("SELECT * FROM farm_fields WHERE farmId=:farmId ORDER BY name COLLATE NOCASE,id") suspend fun fields(farmId:String):List<FarmField>
    @Query("SELECT * FROM farm_fields WHERE id=:id") suspend fun field(id:String):FarmField?
    @Query("SELECT * FROM farm_activities WHERE fieldId=:id ORDER BY eventDate DESC,createdAt DESC,id DESC LIMIT 200") suspend fun activities(id:String):List<FarmActivity>
    @Query("SELECT farm_fields.id AS fieldId, farm_fields.name AS fieldName, farms.name AS farmName FROM farm_fields JOIN farms ON farms.id=farm_fields.farmId ORDER BY farms.name COLLATE NOCASE,farm_fields.name COLLATE NOCASE,farm_fields.id") suspend fun choices():List<FieldChoice>
}
object FarmMigrations {
    val FROM_1_TO_2=object:Migration(1,2) {
        override fun migrate(db:SupportSQLiteDatabase) {
            db.execSQL("CREATE TABLE IF NOT EXISTS `farms` (`id` TEXT NOT NULL, `name` TEXT NOT NULL, `location` TEXT NOT NULL, `createdAt` INTEGER NOT NULL, `updatedAt` INTEGER NOT NULL, PRIMARY KEY(`id`))")
            db.execSQL("CREATE TABLE IF NOT EXISTS `farm_fields` (`id` TEXT NOT NULL, `farmId` TEXT NOT NULL, `name` TEXT NOT NULL, `areaHa` REAL, `createdAt` INTEGER NOT NULL, `updatedAt` INTEGER NOT NULL, PRIMARY KEY(`id`), FOREIGN KEY(`farmId`) REFERENCES `farms`(`id`) ON UPDATE NO ACTION ON DELETE RESTRICT)")
            db.execSQL("CREATE INDEX IF NOT EXISTS `index_farm_fields_farmId` ON `farm_fields` (`farmId`)")
            db.execSQL("CREATE TABLE IF NOT EXISTS `farm_activities` (`id` TEXT NOT NULL, `fieldId` TEXT NOT NULL, `kind` TEXT NOT NULL, `cropId` TEXT NOT NULL, `eventDate` TEXT NOT NULL, `notes` TEXT NOT NULL, `createdAt` INTEGER NOT NULL, `updatedAt` INTEGER NOT NULL, PRIMARY KEY(`id`), FOREIGN KEY(`fieldId`) REFERENCES `farm_fields`(`id`) ON UPDATE NO ACTION ON DELETE RESTRICT)")
            db.execSQL("CREATE INDEX IF NOT EXISTS `index_farm_activities_fieldId` ON `farm_activities` (`fieldId`)")
            db.execSQL("ALTER TABLE `observations` ADD COLUMN `fieldId` TEXT REFERENCES `farm_fields`(`id`) ON UPDATE NO ACTION ON DELETE SET NULL")
            db.execSQL("CREATE INDEX IF NOT EXISTS `index_observations_fieldId` ON `observations` (`fieldId`)")
        }
    }
}
