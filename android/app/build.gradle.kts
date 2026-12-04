plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

// The GitHub workflow passes the version and the signing key; local builds fall back to defaults.
val keystorePath: String? = System.getenv("TAPEDECK_KEYSTORE")

android {
    namespace = "app.tapedeck.player"
    compileSdk = 35

    defaultConfig {
        applicationId = "app.tapedeck.player"
        minSdk = 26 // NewPipeExtractor needs extra setup below Android 8
        targetSdk = 35
        versionCode = (System.getenv("TAPEDECK_VERSION_CODE") ?: "1").toInt()
        versionName = System.getenv("TAPEDECK_VERSION") ?: "dev"
        // yt-dlp brings its own Python, built per processor type: these two cover phones.
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }

    signingConfigs {
        create("release") {
            if (keystorePath != null) {
                storeFile = file(keystorePath)
                storePassword = System.getenv("TAPEDECK_KEYSTORE_PASSWORD")
                keyAlias = "tapedeck"
                keyPassword = System.getenv("TAPEDECK_KEYSTORE_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            // Without the key, it's signed with a throwaway debug key: it installs, but
            // updating then needs an uninstall first.
            signingConfig = signingConfigs.getByName(if (keystorePath != null) "release" else "debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
    }

    packaging {
        jniLibs { useLegacyPackaging = true }  // yt-dlp's Python runs from the unpacked libraries
        resources {
            excludes += setOf(
                "/META-INF/{AL2.0,LGPL2.1}",
                "META-INF/DEPENDENCIES",
                "META-INF/LICENSE*",
                "META-INF/NOTICE*",
                "META-INF/INDEX.LIST",
                "module-info.class",
                "META-INF/versions/*/module-info.class",
            )
        }
    }

    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }

    // A list of the app's libraries for the Play Store, which BPB doesn't use. Making it reads
    // Gradle's whole dependency graph, which yt-dlp's library makes Gradle trip over
    // (collectReleaseDependencies fails); the APK doesn't need it.
    dependenciesInfo {
        includeInApk = false
        includeInBundle = false
    }
}

// With android.dependency.useConstraints=false (see gradle.properties), this Android Gradle plugin
// compares the compile and runtime classpaths with a task of its own instead, and that task fails
// on its own inputs ("Could not serialize value of type Info"). It only compares versions, so
// it's switched off: matched by its class, and by its name in case the class is renamed.
tasks.configureEach {
    val type = javaClass.name
    if ("ClasspathCheck" in type || "ClasspathComparison" in type ||
        (name.startsWith("check") && name.endsWith("Classpath"))
    ) {
        enabled = false
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-core")  // the rest are in Icons.kt
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.core:core-ktx:1.15.0")

    implementation("androidx.media3:media3-exoplayer:1.5.1")
    implementation("androidx.media3:media3-session:1.5.1")
    implementation("androidx.media3:media3-datasource-okhttp:1.5.1")

    implementation("com.github.TeamNewPipe:NewPipeExtractor:v0.26.5")
    // yt-dlp, with Python and QuickJS (for YouTube's JavaScript challenges): the second try
    // when NewPipe can't get a song, and it updates itself.
    implementation("io.github.junkfood02.youtubedl-android:library:0.18.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    implementation("io.coil-kt:coil-compose:2.7.0")
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
}
