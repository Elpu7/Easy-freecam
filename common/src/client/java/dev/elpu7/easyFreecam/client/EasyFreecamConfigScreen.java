package dev.elpu7.easyFreecam.client;

import dev.elpu7.elib.client.ElibConfigNotifications;
import dev.elpu7.elib.client.gui.DoubleSliderWidget;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Options;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.ContainerObjectSelectionList;
import net.minecraft.client.gui.components.Tooltip;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.client.gui.components.toasts.SystemToast;
import net.minecraft.client.gui.narration.NarratableEntry;
import net.minecraft.client.gui.layouts.LinearLayout;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.options.OptionsSubScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.CommonComponents;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.BooleanSupplier;
import java.util.function.DoubleSupplier;

public final class EasyFreecamConfigScreen extends OptionsSubScreen {
    private static final Component TITLE = Component.translatable("screen.easy-freecam.config");
    private static final SystemToast.SystemToastId SAVE_FAILED = new SystemToast.SystemToastId();
    private static final int BUTTON_GAP = 8;
    private static final int SIDE_MARGIN = 14;
    private static final double MIN_SPEED = 4.0D;
    private static final double MAX_SPEED = 40.0D;
    private static final double MIN_SPRINT_MULTIPLIER = 1.0D;
    private static final double MAX_SPRINT_MULTIPLIER = 8.0D;

    private final EasyFreecamConfig config;
    private boolean dirty;
    private SettingsList settingsList;
    private Button resetButton;
    private Button doneButton;
    private int preferredWidth;
    private final List<Runnable> resetters = new ArrayList<>();

    public EasyFreecamConfigScreen(Screen lastScreen, Options options) {
        super(lastScreen, options, TITLE);
        this.config = EasyFreecamConfigManager.getConfig();
    }

    @Override
    protected void addContents() {
        resetters.clear();
        preferredWidth = 150;
        List<AbstractWidget> widgets = new ArrayList<>();

        widgets.add(
            createDoubleSlider(
                "option.easy-freecam.horizontal_speed",
                "tooltip.easy-freecam.horizontal_speed",
                MIN_SPEED,
                MAX_SPEED,
                () -> config.horizontalSpeed,
                value -> config.horizontalSpeed = value
            )
        );
        widgets.add(
            createDoubleSlider(
                "option.easy-freecam.vertical_speed",
                "tooltip.easy-freecam.vertical_speed",
                MIN_SPEED,
                MAX_SPEED,
                () -> config.verticalSpeed,
                value -> config.verticalSpeed = value
            )
        );
        widgets.add(
            createDoubleSlider(
                "option.easy-freecam.sprint_multiplier",
                "tooltip.easy-freecam.sprint_multiplier",
                MIN_SPRINT_MULTIPLIER,
                MAX_SPRINT_MULTIPLIER,
                () -> config.sprintMultiplier,
                value -> config.sprintMultiplier = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.smooth_camera_movement",
                "tooltip.easy-freecam.smooth_camera_movement",
                () -> config.smoothCameraMovement,
                value -> config.smoothCameraMovement = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.adjust_speed_with_mouse_wheel",
                "tooltip.easy-freecam.adjust_speed_with_mouse_wheel",
                () -> config.adjustSpeedWithMouseWheel,
                value -> config.adjustSpeedWithMouseWheel = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.show_hand",
                "tooltip.easy-freecam.show_hand",
                () -> config.showHand,
                value -> config.showHand = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.show_player",
                "tooltip.easy-freecam.show_player",
                () -> config.showPlayer,
                value -> config.showPlayer = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.disable_on_damage",
                "tooltip.easy-freecam.disable_on_damage",
                () -> config.disableOnDamage,
                value -> config.disableOnDamage = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.allow_food",
                "tooltip.easy-freecam.allow_food",
                () -> config.allowFood,
                value -> config.allowFood = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.allow_drinks",
                "tooltip.easy-freecam.allow_drinks",
                () -> config.allowDrinks,
                value -> config.allowDrinks = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.allow_elytra_rockets",
                "tooltip.easy-freecam.allow_elytra_rockets",
                () -> config.allowElytraRockets,
                value -> config.allowElytraRockets = value
            )
        );
        widgets.add(
            createBooleanOption(
                "option.easy-freecam.allow_inventory_actions",
                "tooltip.easy-freecam.allow_inventory_actions",
                () -> config.allowInventoryActions,
                value -> config.allowInventoryActions = value
            )
        );

        double scroll = settingsList == null ? 0 : settingsList.scrollAmount();
        settingsList = layout.addToContents(new SettingsList(widgets));
        settingsList.setScrollAmount(scroll);
    }

    @Override
    protected void addOptions() {
        // The responsive list is built in addContents().
    }

    @Override
    protected void repositionElements() {
        int footerWidth = Math.clamp((width - SIDE_MARGIN * 2 - BUTTON_GAP) / 2, 12, 150);
        resetButton.setWidth(footerWidth);
        doneButton.setWidth(footerWidth);
        super.repositionElements();
        settingsList.updateSize(width, layout);
        settingsList.reflow(width);
    }

    @Override
    protected void addFooter() {
        LinearLayout footer = LinearLayout.horizontal().spacing(BUTTON_GAP);
        resetButton = footer.addChild(Button.builder(
            Component.translatable("button.easy-freecam.reset_defaults"),
            button -> resetToDefaults()
        ).build());
        doneButton = footer.addChild(Button.builder(
            Component.translatable("screen.elib.done"),
            button -> onClose()
        ).build());
        layout.addToFooter(footer);
    }

    @Override
    public void removed() {
        if (dirty) {
            if (EasyFreecamConfigManager.save()) {
                dirty = false;
            } else {
                Minecraft client = Minecraft.getInstance();
                SystemToast.addOrUpdate(client.gui.toastManager(), SAVE_FAILED, TITLE,
                    Component.translatable("message.easy-freecam.config_save_failed"));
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
        Component caption = Component.translatable(key);
        Tooltip tooltip = describe(caption, tooltipKey);
        for (double value : new double[] {minValue, maxValue}) {
            preferredWidth = Math.max(preferredWidth, font.width(sliderLabel(caption, value)) + 12);
        }
        DoubleSliderWidget slider = new DoubleSliderWidget(
            0,
            0,
            150,
            20,
            minValue,
            maxValue,
            0.1D,
            currentValue.getAsDouble(),
            value -> sliderLabel(caption, value),
            value -> tooltip,
            value -> {
                consumer.accept(value);
                dirty = true;
            }
        );
        resetters.add(() -> slider.syncFromValue(currentValue.getAsDouble()));
        return slider;
    }

    private static Component sliderLabel(Component caption, double value) {
        return Options.genericValueLabel(caption, Component.literal(String.format(Locale.ROOT, "%.1f", value)));
    }

    private static Tooltip describe(Component caption, String tooltipKey) {
        return Tooltip.create(CommonComponents.joinLines(caption, Component.translatable(tooltipKey)));
    }

    private Button createBooleanOption(
        String key,
        String tooltipKey,
        BooleanSupplier currentValue,
        java.util.function.Consumer<Boolean> consumer
    ) {
        Component caption = Component.translatable(key);
        Component on = Options.genericValueLabel(caption, Component.translatable("screen.elib.on"));
        Component off = Options.genericValueLabel(caption, Component.translatable("screen.elib.off"));
        preferredWidth = Math.max(preferredWidth, Math.max(font.width(on), font.width(off)) + 12);
        Button button = Button.builder(currentValue.getAsBoolean() ? on : off, widget -> {
            boolean nextValue = !currentValue.getAsBoolean();
            consumer.accept(nextValue);
            widget.setMessage(nextValue ? on : off);
            dirty = true;
        }).tooltip(describe(caption, tooltipKey)).build();
        resetters.add(() -> button.setMessage(currentValue.getAsBoolean() ? on : off));
        return button;
    }

    record Columns(int count, int buttonWidth) {
        static Columns forScreen(int width, int preferredWidth) {
            int available = Math.max(12, width - SIDE_MARGIN * 2 - 4);
            return preferredWidth * 2 + BUTTON_GAP <= available
                ? new Columns(2, preferredWidth)
                : new Columns(1, Math.min(Math.max(200, preferredWidth), available));
        }

        int rowWidth() {
            return count * buttonWidth + (count - 1) * BUTTON_GAP + 4;
        }
    }

    private final class SettingsList extends ContainerObjectSelectionList<SettingsEntry> {
        private final List<AbstractWidget> widgets;
        private int screenWidth;
        private int rowWidth;

        SettingsList(List<AbstractWidget> widgets) {
            super(EasyFreecamConfigScreen.this.minecraft, EasyFreecamConfigScreen.this.width,
                layout.getContentHeight(), layout.getHeaderHeight(), 24);
            this.widgets = List.copyOf(widgets);
            centerListVertically = false;
        }

        void reflow(int width) {
            if (screenWidth == width) {
                return;
            }
            screenWidth = width;
            double scroll = scrollAmount();
            setFocused((GuiEventListener) null);
            clearEntries();
            Columns columns = Columns.forScreen(width, preferredWidth);
            rowWidth = columns.rowWidth();
            for (int i = 0; i < widgets.size(); i += columns.count()) {
                List<AbstractWidget> row = widgets.subList(i, Math.min(i + columns.count(), widgets.size()));
                row.forEach(widget -> widget.setWidth(columns.buttonWidth()));
                addEntry(new SettingsEntry(row));
            }
            setScrollAmount(scroll);
        }

        @Override
        public int getRowWidth() {
            return rowWidth;
        }
    }

    private static final class SettingsEntry extends ContainerObjectSelectionList.Entry<SettingsEntry> {
        private final List<AbstractWidget> widgets;

        SettingsEntry(List<AbstractWidget> widgets) {
            this.widgets = widgets;
        }

        @Override
        public void extractContent(GuiGraphicsExtractor graphics, int mouseX, int mouseY, boolean hovered, float partialTick) {
            int x = getContentX();
            for (AbstractWidget widget : widgets) {
                widget.setPosition(x, getContentYMiddle() - widget.getHeight() / 2);
                widget.extractRenderState(graphics, mouseX, mouseY, partialTick);
                x += widget.getWidth() + BUTTON_GAP;
            }
        }

        @Override
        public List<? extends GuiEventListener> children() {
            return widgets;
        }

        @Override
        public List<? extends NarratableEntry> narratables() {
            return widgets;
        }
    }
}
