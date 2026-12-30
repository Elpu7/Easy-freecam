package dev.elpu7.easyFreecam.client;

import dev.elpu7.easyFreecam.client.EasyFreecamConfigScreen.Columns;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class EasyFreecamConfigLayoutTest {
    @Test
    void wrapsNarrowOrWidelyTranslatedSettingsIntoOneColumn() {
        assertEquals(1, Columns.forScreen(320, 150).count());
        assertEquals(2, Columns.forScreen(400, 150).count());
        assertEquals(1, Columns.forScreen(400, 200).count());
        assertEquals(2, Columns.forScreen(640, 200).count());
    }

    @Test
    void keepsLongLabelsWithinTheScrollableViewport() {
        for (int width : new int[] {160, 240, 320, 427, 640, 960}) {
            Columns columns = Columns.forScreen(width, 420);
            assertTrue(columns.rowWidth() <= width - 28, "Width " + width);
        }
    }
}
