plugins {
    id("com.android.application")
    id("org.jetbrains.compose")
    kotlin("plugin.compose")
}

abstract class StageKnowledgeWebAssets : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceDirectory: DirectoryProperty

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @get:Inject
    abstract val fileSystemOperations: FileSystemOperations

    @TaskAction
    fun stage() {
        val dist = sourceDirectory.get().asFile
        if (!dist.resolve("index.html").isFile || !dist.resolve("assets").isDirectory) {
            throw GradleException(
                "Knowledge assistant assets are missing in $dist. Run npm run build in " +
                    "ai-personal-os-demo, then set -PpersonalOsWebAssetsDir=<dist directory>.",
            )
        }
        fileSystemOperations.sync {
            from(dist)
            into(outputDirectory.dir("knowledge-web"))
        }
    }
}

val knowledgeWebDist = providers.gradleProperty("personalOsWebAssetsDir")
    .map { rootProject.file(it) }
    .orElse(rootProject.file("../ai-personal-os-demo/dist"))

android {
    namespace = "local.personalos.android"
    compileSdk = 37
    defaultConfig {
        applicationId = "local.personalos.demo"
        minSdk = 26
        targetSdk = 36
        versionCode = 13
        versionName = "0.5.0"
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }
    buildFeatures { compose = true }
    sourceSets.getByName("main").assets.srcDir(project(":shared").file("src/commonMain/resources"))
}

androidComponents.onVariants { variant ->
    val stageWeb = tasks.register<StageKnowledgeWebAssets>(
        "stage${variant.name.replaceFirstChar(Char::uppercaseChar)}KnowledgeWebAssets",
    ) {
        sourceDirectory.set(layout.dir(knowledgeWebDist))
    }
    variant.sources.assets?.addGeneratedSourceDirectory(stageWeb, StageKnowledgeWebAssets::outputDirectory)
}

dependencies {
    implementation(project(":shared"))
    implementation(project(":backend-android"))
    implementation("androidx.activity:activity-compose:1.12.0")
    implementation(compose.foundation)
    implementation(compose.material3)
}
