package dev.elpu7.easyFreecam.client;

import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerInput;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class FreecamControllerTest {
    @Test
    void cameraSpeedRetainsVanillaFeelWithItsOwnScrollAndSprintMultipliers() {
        double defaultSpeed = FreecamController.cameraSpeed(EasyFreecamConfig.DEFAULT_HORIZONTAL_SPEED, 1, 1);
        assertEquals(0.9D, defaultSpeed, 1e-7);
        assertEquals(defaultSpeed * 1.25D * 4.0D, FreecamController.cameraSpeed(18, 1.25D, 4));
        assertEquals(2.0D, FreecamController.cameraSpeed(40, 1, 1), 1e-7);
    }

    @Test
    void recognizesBothOutsideDropsAndKeyboardActions() {
        int outside = AbstractContainerMenu.SLOT_CLICKED_OUTSIDE;
        assertTrue(FreecamController.isDropOrOffhandSwap(ContainerInput.PICKUP, outside, 0));
        assertTrue(FreecamController.isDropOrOffhandSwap(ContainerInput.PICKUP, outside, 1));
        assertTrue(FreecamController.isDropOrOffhandSwap(ContainerInput.THROW, 5, 0));
        assertTrue(FreecamController.isDropOrOffhandSwap(ContainerInput.SWAP, 5, 40));
    }

    @Test
    void leavesOrdinaryInventoryManagementAlone() {
        assertFalse(FreecamController.isDropOrOffhandSwap(ContainerInput.PICKUP, 5, 0));
        assertFalse(FreecamController.isDropOrOffhandSwap(ContainerInput.SWAP, 5, 2));
        assertFalse(FreecamController.isDropOrOffhandSwap(ContainerInput.QUICK_MOVE, 5, 0));
        assertFalse(FreecamController.isDropOrOffhandSwap(ContainerInput.QUICK_CRAFT,
            AbstractContainerMenu.SLOT_CLICKED_OUTSIDE, 0));
    }
}
