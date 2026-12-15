package dev.elpu7.easyFreecam.client;

import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerInput;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class FreecamControllerTest {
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
