plugins {
    kotlin("multiplatform") version "2.4.10" apply false
    kotlin("jvm") version "2.4.10" apply false
    kotlin("plugin.compose") version "2.4.10" apply false
    kotlin("plugin.serialization") version "2.4.10" apply false
    id("org.jetbrains.compose") version "1.12.0" apply false
    id("com.android.kotlin.multiplatform.library") version "9.2.1" apply false
    id("com.android.application") version "9.2.1" apply false
    id("com.android.library") version "9.2.1" apply false
}

val verifySoftGlassSource by tasks.registering {
    group = "verification"
    description = "Reject any change or added Kotlin file in pinned upstream SoftGlass."
    doLast {
        val archive = file("vendor/softglass-source.zip")
        val archiveHash = java.security.MessageDigest.getInstance("SHA-256").digest(archive.readBytes()).joinToString("") { "%02x".format(it) }
        check(archiveHash == "dc6ee24936c274708b19680634425a7ca3c09a677356361b73bc671916c785c8") { "Pinned upstream archive changed" }
        val vendor = file("vendor/SoftGlass-ec6a3436b63efae8e1e10b85b4b08d4aba79b775")
        java.util.zip.ZipFile(archive).use { zip ->
            val entries = zip.entries().asSequence().filter { it.name.contains("/src/") && it.name.endsWith(".kt") }.toList()
            check(entries.size == 53) { "Unexpected upstream source archive" }
            check(fileTree(vendor.resolve("src")).matching { include("**/*.kt") }.files.size == entries.size) { "Unexpected Kotlin source added or removed" }
            entries.forEach { entry ->
                val source = file("vendor/${entry.name}")
                check(source.exists() && zip.getInputStream(entry).use { it.readBytes() }.contentEquals(source.readBytes())) { "Upstream Kotlin changed: ${entry.name}" }
            }
            println("PASS: ${entries.size} original Kotlin files byte-identical; 0 modified; 0 added.")
        }
    }
}
subprojects {
    tasks.configureEach {
        if (name.startsWith("compileKotlin") || name == "compileAndroidMain") dependsOn(rootProject.tasks.named("verifySoftGlassSource"))
    }
}
