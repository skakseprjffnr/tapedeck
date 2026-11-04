// Tapedeck's NewPipe helper: NewPipeExtractor behind a tiny command line, built into one jar.
//   gradle -p desktop/newpipe jar   →   desktop/newpipe/build/libs/tapedeck-newpipe.jar
plugins {
    java
}

repositories {
    mavenCentral()
    maven("https://jitpack.io")  // NewPipeExtractor
}

dependencies {
    implementation("com.github.TeamNewPipe:NewPipeExtractor:v0.26.5")
}

tasks.withType<JavaCompile> {
    options.release.set(17)  // runs on Java 17 and later, whatever JDK builds it
    options.encoding = "UTF-8"
}

// Everything in one jar, so Tapedeck runs it with "java -jar".
tasks.jar {
    archiveFileName.set("tapedeck-newpipe.jar")
    manifest { attributes["Main-Class"] = "tapedeck.NewPipeHelper" }
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
    from({ configurations.runtimeClasspath.get().filter { it.name.endsWith(".jar") }.map { zipTree(it) } })
    exclude("META-INF/*.SF", "META-INF/*.DSA", "META-INF/*.RSA", "module-info.class",
        "META-INF/versions/*/module-info.class")
}
