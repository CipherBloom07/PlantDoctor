package zw.farmhandy.plantdoctor.data

import java.security.KeyFactory
import java.security.Signature
import java.security.interfaces.RSAPublicKey
import java.security.spec.X509EncodedKeySpec

internal object PackCrypto {
    fun verify(publicDer:ByteArray,payload:ByteArray,signature:ByteArray):Boolean=try {
        require(publicDer.size in 1..1024 && payload.size in 1..262144 && signature.size==384)
        val key=KeyFactory.getInstance("RSA").generatePublic(X509EncodedKeySpec(publicDer)) as RSAPublicKey
        require(key.modulus.bitLength()==3072)
        Signature.getInstance("SHA256withRSA").run{initVerify(key);update(payload);verify(signature)}
    }catch(_:Exception){false}
    fun newer(incoming:Int,current:Int)=incoming>0 && current>=0 && incoming>current
}
