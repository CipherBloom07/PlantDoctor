package zw.farmhandy.plantdoctor.data
import org.junit.Assert.*
import org.junit.Test
import java.security.KeyPairGenerator
import java.security.Signature
class PackCryptoTest {
    @Test fun signatureAndTamper(){
        val kp=KeyPairGenerator.getInstance("RSA").apply{initialize(3072)}.generateKeyPair()
        val data="fictional test pack".toByteArray()
        val sig=Signature.getInstance("SHA256withRSA").run{initSign(kp.private);update(data);sign()}
        assertTrue(PackCrypto.verify(kp.public.encoded,data,sig))
        assertFalse(PackCrypto.verify(kp.public.encoded,"altered".toByteArray(),sig))
        sig[0]=(sig[0].toInt() xor 1).toByte()
        assertFalse(PackCrypto.verify(kp.public.encoded,data,sig))
    }
    @Test fun versionGate(){
        assertTrue(PackCrypto.newer(1,0));assertTrue(PackCrypto.newer(3,2))
        assertFalse(PackCrypto.newer(2,2));assertFalse(PackCrypto.newer(1,2));assertFalse(PackCrypto.newer(0,0))
    }
}
