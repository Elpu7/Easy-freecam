package dev.elpu7.easyFreecam.client;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class EasyFreecamConfigManagerTest {
    @Test
    void retainsExistingChoicesAndUsesDefaultsForMissingFields(@TempDir Path directory) throws IOException {
        Path config = directory.resolve("easy-freecam.json");
        Files.writeString(config, """
            {"showHand": true, "allowDrinks": false, "horizontalSpeed": 27.5}
            """);

        EasyFreecamConfigManager.initialize(directory);
        EasyFreecamConfig loaded = EasyFreecamConfigManager.getConfig();
        assertTrue(loaded.showHand);
        assertFalse(loaded.allowDrinks);
        assertEquals(27.5D, loaded.horizontalSpeed);
        assertEquals(EasyFreecamConfig.DEFAULT_VERTICAL_SPEED, loaded.verticalSpeed);
        assertTrue(EasyFreecamConfigManager.save());

        EasyFreecamConfigManager.initialize(directory);
        assertEquals(27.5D, EasyFreecamConfigManager.getConfig().horizontalSpeed);
        assertFalse(EasyFreecamConfigManager.getConfig().allowDrinks);
    }
}
