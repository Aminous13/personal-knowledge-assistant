plugins {
    id("com.android.library")
    id("com.chaquo.python") version "17.2.0"
}

android {
    namespace = "com.aipersonalos.backend"
    compileSdk = 36
    defaultConfig {
        minSdk = 24
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
        consumerProguardFiles("consumer-rules.pro")
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

chaquopy {
    defaultConfig {
        version = "3.13"
        providers.gradleProperty("personalOsBuildPython").orNull?.let { buildPython(it) }
        extractPackages("app")
        pyc { src = false }
        pip {
            options("--extra-index-url", "https://pypi.flet.dev/")
            install("-r", project.file("requirements-android.txt").absolutePath)
        }
    }
    sourceSets {
        getByName("main") {
            srcDir(project.file("../../backend"))
            include("app/**/*.py", "app/db/migrations/script.py.mako", "mobile_backend.py")
            exclude("app/cli.py", "**/__pycache__/**")
        }
    }
}

dependencies {
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
    androidTestImplementation("androidx.test:runner:1.7.0")
}
