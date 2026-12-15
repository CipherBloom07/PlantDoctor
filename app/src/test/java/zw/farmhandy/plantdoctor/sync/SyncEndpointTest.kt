package zw.farmhandy.plantdoctor.sync
import org.junit.Assert.*
import org.junit.Test
class SyncEndpointTest {
    @Test fun httpsOnly(){
        assertEquals("https://example.org",SyncEndpoint.normalize("https://EXAMPLE.org:443/"))
        assertEquals("https://example.org:8443",SyncEndpoint.normalize("https://example.org:8443"))
    }
    @Test fun rejectUnsafe(){
        for(v in listOf("http://example.org","https://user@example.org","https://example.org/path","https://example.org/?x=1","https://example.org/#x")){
            try{SyncEndpoint.normalize(v);fail(v)}catch(_:Exception){}
        }
    }
}
