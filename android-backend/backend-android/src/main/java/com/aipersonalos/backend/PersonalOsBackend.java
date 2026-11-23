package com.aipersonalos.backend;

import android.content.Context;
import android.os.Looper;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/** Application-process entry point. All operations which touch Python run off the UI thread. */
public final class PersonalOsBackend {
    private static PersonalOsBackend instance;
    private final Context context;
    private final File directory;
    private final AndroidCredentialVault vault;
    private PyObject runtime;

    private PersonalOsBackend(Context context) {
        this.context = context;
        directory = new File(context.getNoBackupFilesDir(), "personal-os");
        vault = new AndroidCredentialVault(context);
    }

    public static synchronized PersonalOsBackend get(Context context) {
        if (instance == null) {
            instance = new PersonalOsBackend(context.getApplicationContext());
        }
        return instance;
    }

    private static void requireWorkerThread() {
        if (Looper.getMainLooper() == Looper.myLooper()) {
            throw new IllegalStateException("Run the backend operation on a background thread.");
        }
    }

    private PyObject module() {
        if (!Python.isStarted()) {
            Python.start(new AndroidPlatform(context));
        }
        return Python.getInstance().getModule("mobile_backend");
    }

    private PyObject runtime() {
        if (runtime == null) {
            runtime = module().callAttr("MobileBackend", directory.getAbsolutePath(), vault);
        }
        return runtime;
    }

    public synchronized void start() {
        requireWorkerThread();
        runtime();
    }

    public synchronized void stop() {
        requireWorkerThread();
        if (runtime != null) {
            PyObject closing = runtime;
            runtime = null;
            try {
                closing.callAttr("close");
            } finally {
                closing.close();
            }
        }
    }

    public synchronized String request(String method, String path, String jsonBody, String idempotencyKey) {
        requireWorkerThread();
        return runtime().callAttr("request", method, path, jsonBody, idempotencyKey).toString();
    }

    /** Private WebView bridge. Model keys can only be set through this native channel. */
    public synchronized String knowledgeRequest(String command) {
        requireWorkerThread();
        return runtime().callAttr("knowledge_request", command).toString();
    }

    /** A native-only call from the host credential settings screen. */
    public synchronized void setCredential(String key, String model) {
        requireWorkerThread();
        runtime().callAttr("set_credential", key, model);
    }

    /** Export a verified SQLite snapshot. The caller owns and closes the destination stream. */
    public synchronized String backupTo(OutputStream destination) throws IOException {
        requireWorkerThread();
        stop();
        try {
            JSONObject snapshot = new JSONObject(module().callAttr("take_backup", directory.getAbsolutePath()).toString());
            try (InputStream input = new FileInputStream(snapshot.getString("path"))) {
                copy(input, destination);
                destination.flush();
            }
            return snapshot.getString("sha256");
        } catch (JSONException error) {
            throw new IOException("Invalid database snapshot description.", error);
        }
    }

    /** Import only after the application user confirms the displayed SHA-256. */
    public synchronized void restoreFrom(InputStream source, String sha256, boolean confirmed) throws IOException {
        requireWorkerThread();
        if (!confirmed || sha256 == null || !sha256.matches("[0-9a-fA-F]{64}")) {
            throw new IllegalArgumentException("Confirm the backup's SHA-256 before restoring.");
        }
        stop();
        File backups = new File(directory, "backups");
        if (!backups.isDirectory() && !backups.mkdirs()) {
            throw new IOException("Cannot create private backup directory.");
        }
        File staged = File.createTempFile("import-", ".sqlite3", backups);
        try {
            try (OutputStream output = new FileOutputStream(staged)) {
                copy(source, output);
            }
            module().callAttr("install_backup", directory.getAbsolutePath(), staged.getAbsolutePath(), sha256, true);
        } finally {
            // This temporary file is a private copy of the caller's selected file.
            staged.delete();
        }
    }

    private static void copy(InputStream source, OutputStream destination) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = source.read(buffer)) != -1) {
            destination.write(buffer, 0, count);
        }
    }
}
