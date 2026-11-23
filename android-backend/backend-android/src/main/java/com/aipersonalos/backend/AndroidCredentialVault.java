package com.aipersonalos.backend;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.AtomicFile;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.util.Arrays;
import java.util.UUID;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AndroidCredentialVault {
    private static final String ALIAS = "ai-personal-os.bailian.aes.v1";
    private static final int IV_LENGTH = 12;
    private static final int TAG_BITS = 128;
    private final File directory;

    AndroidCredentialVault(Context context) {
        directory = new File(context.getNoBackupFilesDir(), "personal-os-credentials");
    }

    private AtomicFile entry(String reference) {
        if (!UUID.fromString(reference).toString().equals(reference)) {
            throw new IllegalArgumentException("Invalid credential reference.");
        }
        return new AtomicFile(new File(directory, reference + ".gcm"));
    }

    private SecretKey key(boolean create) throws GeneralSecurityException, IOException {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        SecretKey existing = (SecretKey) store.getKey(ALIAS, null);
        if (existing != null || !create) {
            return existing;
        }
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setKeySize(256)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .build());
        return generator.generateKey();
    }

    public synchronized String get(String reference) throws GeneralSecurityException, IOException {
        AtomicFile file = entry(reference);
        if (!file.getBaseFile().exists()) {
            return null;
        }
        SecretKey secretKey = key(false);
        if (secretKey == null) {
            return null;
        }
        byte[] encrypted = file.readFully();
        if (encrypted.length <= IV_LENGTH + TAG_BITS / Byte.SIZE) {
            throw new IOException("Invalid credential record.");
        }
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, secretKey, new GCMParameterSpec(TAG_BITS, encrypted, 0, IV_LENGTH));
        cipher.updateAAD(reference.getBytes(StandardCharsets.US_ASCII));
        byte[] cleartext = cipher.doFinal(encrypted, IV_LENGTH, encrypted.length - IV_LENGTH);
        try {
            return new String(cleartext, StandardCharsets.UTF_8);
        } finally {
            Arrays.fill(cleartext, (byte) 0);
        }
    }

    public synchronized void put(String reference, String value) throws GeneralSecurityException, IOException {
        AtomicFile file = entry(reference);
        if (!directory.isDirectory() && !directory.mkdirs()) {
            throw new IOException("Cannot create credential directory.");
        }
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key(true));
        cipher.updateAAD(reference.getBytes(StandardCharsets.US_ASCII));
        byte[] cleartext = value.getBytes(StandardCharsets.UTF_8);
        byte[] encrypted;
        try {
            encrypted = cipher.doFinal(cleartext);
        } finally {
            Arrays.fill(cleartext, (byte) 0);
        }
        byte[] iv = cipher.getIV();
        if (iv.length != IV_LENGTH) {
            throw new GeneralSecurityException("Unexpected encryption IV length.");
        }
        FileOutputStream output = file.startWrite();
        try {
            output.write(iv);
            output.write(encrypted);
            file.finishWrite(output);
        } catch (IOException | RuntimeException error) {
            file.failWrite(output);
            throw error;
        }
    }

    public synchronized void delete(String reference) throws IOException {
        AtomicFile file = entry(reference);
        file.delete();
        if (file.getBaseFile().exists()) {
            throw new IOException("Cannot remove credential record.");
        }
    }
}
