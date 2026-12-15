plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.kapt")
}
val educationKey = providers.gradleProperty("mundawiseEducationPublicKey").orElse("").get()
require(educationKey.length <= 1500 && educationKey.matches(Regex("[A-Za-z0-9+/=]*"))) { "Invalid education public key encoding" }
android {
    buildFeatures { buildConfig = true }
    namespace = "zw.farmhandy.plantdoctor"
    compileSdk = 35
    defaultConfig {
        applicationId = "zw.farmhandy.plantdoctor"
        minSdk = 21
        targetSdk = 35
        versionCode = 14
        versionName = "0.13.0-dev"
        buildConfigField("String", "EDUCATION_PUBLIC_KEY", "\""+educationKey+"\"")
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildTypes {
        debug { applicationIdSuffix = ".dev" }
        release { isMinifyEnabled = true }
    }
}
androidComponents {
    beforeVariants(selector().withBuildType("release")) { it.enable = false }
}
dependencies {
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.room:room-runtime:2.6.1")
    implementation("androidx.room:room-ktx:2.6.1")
    kapt("androidx.room:room-compiler:2.6.1")
    debugImplementation("org.tensorflow:tensorflow-lite:2.14.0")
    debugImplementation("androidx.exifinterface:exifinterface:1.3.7")
    testImplementation("junit:junit:4.13.2")
}
