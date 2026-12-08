package com.forgottenlab.cievidence;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Intentional failure for the dispatch-only CI evidence probe.
 * Not part of SmartORM product tests.
 */
class IntentionalFailureTest {
    @Test
    void alwaysFailsForEvidenceProbe() {
        assertTrue(false, "intentional failure for CI evidence preservation probe");
    }
}