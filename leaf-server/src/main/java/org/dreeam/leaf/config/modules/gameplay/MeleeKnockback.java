package org.dreeam.leaf.config.modules.gameplay;

import org.dreeam.leaf.config.ConfigCategory;
import org.dreeam.leaf.config.ConfigModule;

public final class MeleeKnockback extends ConfigModule {

    public static volatile boolean immediateFlush = false;
    public static volatile boolean synchronize = false;
    public static volatile boolean preventDuplicateVelocity = false;

    public String basePath() {
        return ConfigCategory.GAMEPLAY.basePath() + ".combat";
    }

    @Override
    public void onLoaded() {
        immediateFlush = globalConfig.getBoolean(basePath() + ".immediate-knockback-flush", false);
        synchronize = globalConfig.getBoolean(basePath() + ".knockback-synchronization", false);
        preventDuplicateVelocity = globalConfig.getBoolean(basePath() + ".prevent-duplicate-velocity", false);
    }
}
