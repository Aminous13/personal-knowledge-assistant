import org.jetbrains.compose.desktop.application.dsl.TargetFormat
plugins { kotlin("jvm"); id("org.jetbrains.compose"); kotlin("plugin.compose") }
dependencies {
    implementation(project(":shared"))
    implementation(compose.desktop.currentOs)
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.9.0")
}
val portableNames = providers.provider {
    configurations.runtimeClasspath.get().files.mapIndexed { index, dependency ->
        dependency.canonicalPath to "dep-${index.toString().padStart(3,'0')}-${dependency.name}"
    }.toMap()
}
tasks.named<Jar>("jar") {
    archiveFileName.set("PersonalOS.jar")
    doFirst { manifest.attributes("Class-Path" to portableNames.get().values.joinToString(" ")) }
}
tasks.register<Sync>("preparePortableInput") {
    dependsOn(tasks.named("jar"))
    from(configurations.runtimeClasspath) {
        eachFile { name = portableNames.get()[file.canonicalPath] ?: error("Unknown runtime dependency: $file") }
    }
    from(tasks.named<Jar>("jar").flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("portable-input"))
}
compose.desktop {
    application {
        mainClass = "local.personalos.desktop.MainKt"
        nativeDistributions {
            targetFormats(TargetFormat.Exe)
            packageName = "PersonalOS"
            packageVersion = "0.2.2"
            modules("java.management", "java.prefs", "jdk.unsupported")
            windows { shortcut = true; menu = true; upgradeUuid = "b53d686b-94ab-4cd6-ac63-e64869ed66ea" }
        }
    }
}
