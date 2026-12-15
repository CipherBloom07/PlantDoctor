package zw.farmhandy.plantdoctor.domain
/** Conservative decode budget; no original full-resolution bitmap allocation. */
internal object ThumbnailBudget {
    fun sample(width:Int,height:Int):Int? {
        if(width<=0 || height<=0 || width.toLong()*height.toLong()>30_000_000L)return null
        var sample=1
        while((maxOf(width,height).toLong()+sample-1)/sample>640)sample*=2
        return sample
    }
}
