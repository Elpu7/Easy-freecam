package dev.elpu7.easyFreecam.client;

import dev.elpu7.elib.client.ElibConfigNotifications;
import dev.elpu7.elib.client.gui.DoubleSliderWidget;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.Options;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.CycleButton;
import net.minecraft.client.gui.components.Tooltip;
import net.minecraft.client.gui.layouts.GridLayout;
import net.minecraft.client.gui.layouts.LinearLayout;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.options.OptionsSubScreen;
import net.minecraft.network.chat.Component;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.BooleanSupplier;
import java.util.function.DoubleSupplier;

public final class EasyFreecamConfigScreen extends OptionsSubScreen {
    private static final Component TITLE = Component.translatable("screen.easy-freecam.config");
    private static final double MIN_SPEED = 4.0D;
    private static final double MAX_SPEED = 40.0D;
    private static final double MIN_SPRINT_MULTIPLIER = 1.0D;
    private static final double MAX_SPRINT_MULTIPLIER = 8.0D;

    private final EasyFreecamConfig config;
    private boolean dirty;
    private final List<Runnable> resetters = new ArrayList<>();

    public EasyFreecamConfigScreen(Screen lastScreen, Options options) {
        super(lastScreen, options, TITLE);
        this.config = EasyFreecamConfigManager.getConfig();
    }

    @Override
    protected void addContents() {
        resetters.clear();

        GridLayout optionsGrid = new GridLayout().columnSpacing(8).rowSpacing(4);
        GridLayout.RowHelper rows = optionsGrid.createRowHelper(2);

        rows.addChild(
            createDoubleSlider(
                "option.easy-freecam.horizontal_speed",
                "tooltip.easy-freecam.horizontal_speed",
                MIN_SPEED,
                MAX_SPEED,
                () -> config.horizontalSpeed,
                value -> config.horizontalSpeed = value
            )
        );
        rows.addChild(
            createDoubleSlider(
                "option.easy-freecam.vertical_speed",
                "tooltip.easy-freecam.vertical_speed",
                MIN_SPEED,
                MAX_SPEED,
                () -> config.verticalSpeed,
                value -> config.verticalSpeed = value
            )
        );
        rows.addChild(
            createDoubleSlider(
                "option.easy-freecam.sprint_multiplier",
                "tooltip.easy-freecam.sprint_multiplier",
                MIN_SPRINT_MULTIPLIER,
                MAX_SPRINT_MULTIPLIER,
                () -> config.sprintMultiplier,
                value -> config.sprintMultiplier = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.smooth_camera_movement",
                "tooltip.easy-freecam.smooth_camera_movement",
                () -> config.smoothCameraMovement,
                value -> config.smoothCameraMovement = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.adjust_speed_with_mouse_wheel",
                "tooltip.easy-freecam.adjust_speed_with_mouse_wheel",
                () -> config.adjustSpeedWithMouseWheel,
                value -> config.adjustSpeedWithMouseWheel = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.show_hand",
                "tooltip.easy-freecam.show_hand",
                () -> config.showHand,
                value -> config.showHand = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.show_player",
                "tooltip.easy-freecam.show_player",
                () -> config.showPlayer,
                value -> config.showPlayer = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.disable_on_damage",
                "tooltip.easy-freecam.disable_on_damage",
                () -> config.disableOnDamage,
                value -> config.disableOnDamage = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.allow_food",
                "tooltip.easy-freecam.allow_food",
                () -> config.allowFood,
                value -> config.allowFood = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.allow_drinks",
                "tooltip.easy-freecam.allow_drinks",
                () -> config.allowDrinks,
                value -> config.allowDrinks = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.allow_elytra_rockets",
                "tooltip.easy-freecam.allow_elytra_rockets",
                () -> config.allowElytraRockets,
                value -> config.allowElytraRockets = value
            )
        );
        rows.addChild(
            createBooleanOption(
                "option.easy-freecam.allow_inventory_actions",
                "tooltip.easy-freecam.allow_inventory_actions",
                () -> config.allowInventoryActions,
                value -> config.allowInventoryActions = value
            )
        );

        layout.addToContents(
            optionsGrid,
            settings -> settings.alignHorizontallyCenter().alignVerticallyMiddle()
        );
    }

    @Override
    protected void addOptions() {
        // The compact grid is built in addContents() instead of a scrolling OptionsList.
    }

    @Override
    protected void addFooter() {
        LinearLayout footer = LinearLayout.horizontal().spacing(8);
        footer.addChild(Button.builder(
            Component.translatable("button.easy-freecam.reset_defaults"),
            button -> resetToDefaults()
        ).width(150).build());
        footer.addChild(Button.builder(
            Component.translatable("screen.elib.done"),
            button -> onClose()
        ).width(150).build());
        layout.addToFooter(footer);
    }

    @Override
    public void removed() {
        if (dirty && !EasyFreecamConfigManager.save()) {
            Minecraft client = Minecraft.getInstance();
            if (client.player != null) {
                client.player.sendOverlayMessage(Component.translatable("message.easy-freecam.config_save_failed"));
            }
        }
        super.removed();
    }

    private void resetToDefaults() {
        config.resetToDefaults();
        dirty = true;
        resetters.forEach(Runnable::run);
        ElibConfigNotifications.reset();
    }

    private DoubleSliderWidget createDoubleSlider(
        String key,
        String tooltipKey,
        double minValue,
        double maxValue,
        DoubleSupplier currentValue,
        java.util.function.DoubleConsumer consumer
    ) {
        Tooltip tooltip = Tooltip.create(Component.translatable(tooltipKey));
        DoubleSliderWidget slider = new DoubleSliderWidget(
            0,
            0,
            150,
            20,
            minValue,
            maxValue,
            0.1D,
            currentValue.getAsDouble(),
            value -> Component.empty()
                .append(Component.translatable(key))
                .append(": ")
                .append(Component.literal(String.format(Locale.ROOT, "%.1f", value))),
            value -> tooltip,
            value -> {
                consumer.accept(value);
                dirty = true;
            }
        );
        resetters.add(() -> slider.syncFromValue(currentValue.getAsDouble()));
        return slider;
    }

    private CycleButton<Boolean> createBooleanOption(
        String key,
        String tooltipKey,
        BooleanSupplier currentValue,
        java.util.function.Consumer<Boolean> consumer
    ) {
        CycleButton<Boolean> button = CycleButton.booleanBuilder(
            Component.translatable("screen.elib.on"),
            Component.translatable("screen.elib.off"),
            currentValue.getAsBoolean()
        ).withTooltip(OptionInstance.cachedConstantTooltip(Component.translatable(tooltipKey)))
            .create(Component.translatable(key), (widget, value) -> {
                consumer.accept(value);
                dirty = true;
            });
        resetters.add(() -> button.setValue(currentValue.getAsBoolean()));
        return button;
    }
}
