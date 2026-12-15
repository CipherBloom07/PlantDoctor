package zw.farmhandy.plantdoctor.domain
import org.junit.Assert.*
import org.junit.Test
class FarmRecordRulesTest {
    @Test fun validNamesAndArea(){
        assertEquals("Field A",FarmRecordRules.name(" Field A "))
        assertNull(FarmRecordRules.area(""))
        assertEquals(2.5,FarmRecordRules.area("2.5")!!,0.0)
        assertEquals(FarmRecordRules.today(),FarmRecordRules.date(FarmRecordRules.today()))
    }
    @Test fun rejectsInvalidArea(){
        for(value in listOf("NaN","Infinity","0","-2","1e10","1000001","abc")){
            try{FarmRecordRules.area(value);fail(value)}catch(_:IllegalArgumentException){}
        }
    }
    @Test fun rejectsInvalidDateAndName(){
        for(value in listOf("2025-02-30","2099-01-01","2025-1-1")){
            try{FarmRecordRules.date(value);fail(value)}catch(_:Exception){}
        }
        try{FarmRecordRules.name(" ");fail("blank name")}catch(_:IllegalArgumentException){}
    }
}
