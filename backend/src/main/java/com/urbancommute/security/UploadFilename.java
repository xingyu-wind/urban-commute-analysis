package com.urbancommute.security;

import java.util.Locale;

/** Display metadata only. Never use this value to resolve a storage path. */
final class UploadFilename {
    private UploadFilename() {}
    static String extension(String name) {
        if (name == null || name.codePointCount(0, name.length()) > 100 || name.contains("..")
                || !name.matches("[\\p{L}\\p{N}_][\\p{L}\\p{N}\\p{M}_ .()\\-]*\\.(?i:csv|json)"))
            throw new OperationFailure(400, "INVALID_FILENAME");
        return name.substring(name.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
    }
}
