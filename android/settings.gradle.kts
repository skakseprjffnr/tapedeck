// Google's mirror of Maven Central comes first: Maven Central turns busy build machines away
// ("429 Too Many Requests"), and each tag build downloads everything again. Anything the mirror
// lacks still comes from Maven Central itself.
pluginManagement {
    repositories {
        google()
        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        mavenCentral()
        maven("https://jitpack.io") // NewPipeExtractor
    }
}
rootProject.name = "BPB"
include(":app")
