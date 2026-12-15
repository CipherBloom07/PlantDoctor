package zw.farmhandy.plantdoctor.domain
import org.junit.Assert.*
import org.junit.Test
class ThumbnailBudgetTest {
    @Test fun bounded(){
        assertEquals(1,ThumbnailBudget.sample(640,480))
        assertEquals(2,ThumbnailBudget.sample(641,480))
        assertEquals(8,ThumbnailBudget.sample(4000,3000))
        assertNull(ThumbnailBudget.sample(10000,10000))
        assertNull(ThumbnailBudget.sample(Int.MAX_VALUE,Int.MAX_VALUE))
        assertNull(ThumbnailBudget.sample(0,100))
    }
}
