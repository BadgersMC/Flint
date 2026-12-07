package org.dreeam.leaf.util;

/**
 * Bounded landing prediction ported from Fuji's opt-in melee knockback synchronization.
 */
public final class KnockbackPrediction {

    public static final double MAX_GROUND_DISTANCE = 1.3;
    public static final int MIN_LATENCY_MILLIS = 25;
    private static final int MAX_PREDICTION_TICKS = 8;
    private static final double AIR_DRAG = 0.98;

    private KnockbackPrediction() {
    }

    public static boolean predictsLanding(double verticalVelocity, final double groundDistance,
                                          final double gravity, final int latencyMillis, final float tickRate) {
        if (!Double.isFinite(verticalVelocity) || !(groundDistance > 0 && groundDistance <= MAX_GROUND_DISTANCE)
            || !(gravity > 0 && Double.isFinite(gravity)) || latencyMillis < MIN_LATENCY_MILLIS
            || !(tickRate > 0 && Float.isFinite(tickRate))) {
            return false;
        }

        final int ticks = Math.min(MAX_PREDICTION_TICKS,
            (int) Math.ceil(Math.max(1, latencyMillis - MIN_LATENCY_MILLIS) * (double) tickRate / 1000));
        double height = groundDistance;
        for (int tick = 0; tick < ticks; tick++) {
            height += verticalVelocity;
            if (height <= 0) {
                return true;
            }
            verticalVelocity = (verticalVelocity - gravity) * AIR_DRAG;
        }
        return false;
    }
}
