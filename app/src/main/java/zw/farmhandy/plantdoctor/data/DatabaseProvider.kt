package zw.farmhandy.plantdoctor.data
import android.content.Context
import androidx.room.Room
/** One Room instance per application process; Activity recreation does not open more pools. */
internal object DatabaseProvider {
    @Volatile private var instance:FarmDatabase?=null
    fun get(context:Context):FarmDatabase=instance ?: synchronized(this){
        instance ?: Room.databaseBuilder(context.applicationContext,FarmDatabase::class.java,"farmhandy.db")
            .addMigrations(FarmMigrations.FROM_1_TO_2,SyncMigration.FROM_2_TO_3).build().also{instance=it}
    }
}
