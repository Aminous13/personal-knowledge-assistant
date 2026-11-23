package com.aipersonalos.backend;

import android.content.Context;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.util.UUID;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;

@RunWith(AndroidJUnit4.class)
public final class BackendSmokeTest {
    @Test
    public void startsBackendAndCreatesGoalInPrivateDatabase() throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        PersonalOsBackend backend = PersonalOsBackend.get(context);
        backend.start();
        try {
            JSONObject health = new JSONObject(backend.request("GET", "/health", null, null));
            assertEquals(200, health.getInt("status"));
            JSONObject goal = new JSONObject(backend.request("POST", "/api/v1/goals",
                    "{\"title\":\"Android smoke\"}", null));
            assertEquals(201, goal.getInt("status"));
        } finally {
            backend.stop();
        }
    }

    @Test
    public void keystoreRoundTrip() throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        AndroidCredentialVault vault = new AndroidCredentialVault(context);
        String reference = UUID.randomUUID().toString();
        try {
            assertNull(vault.get(reference));
            vault.put(reference, "synthetic-android-test-key");
            assertEquals("synthetic-android-test-key", vault.get(reference));
        } finally {
            vault.delete(reference);
        }
        assertNull(vault.get(reference));
    }
}
