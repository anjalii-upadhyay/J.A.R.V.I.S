plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.jarvis.assistant"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.jarvis.assistant"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
        // Phones only: leaves out the emulator (x86) copies of ONNX Runtime, which more than halves the APK.
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    androidResources {
        noCompress += "onnx" // models are read straight from the APK
    }
    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

val onnxVersion = "1.20.0"

dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.microsoft.onnxruntime:onnxruntime-android:$onnxVersion")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303") // the real org.json, Android's is only a stub in JVM tests
    testImplementation("com.microsoft.onnxruntime:onnxruntime:$onnxVersion") // desktop build, for the model test
}

// JVM tests use the desktop ONNX Runtime; the Android one has no desktop native library.
configurations.matching { it.name.contains("UnitTest") && it.name.endsWith("RuntimeClasspath") }.configureEach {
    exclude(group = "com.microsoft.onnxruntime", module = "onnxruntime-android")
}
