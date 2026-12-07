package org.dreeam.leaf.config.modules.opt;

import org.dreeam.leaf.config.ConfigCategory;
import org.dreeam.leaf.config.ConfigModule;

public final class PlayerMovementPacketInterval extends ConfigModule {
    public static volatile int ticks = 2;

    @Override
    public String basePath() {
        return ConfigCategory.PERF.basePath();
    }

    @Override
    public void onLoaded() {
        final int configured = globalConfig.getInt(basePath() + ".player-movement-packet-interval-ticks", 2,
            globalConfig.pickStringRegionBased("Player movement tracking: 1 = every tick (up to 20 Hz); 2 = vanilla cadence. Other values use vanilla timing.",
                "Player movement tracking: 1 = every tick (up to 20 Hz); 2 = vanilla cadence."));
        ticks = configured == 1 ? 1 : 2;
    }
}
