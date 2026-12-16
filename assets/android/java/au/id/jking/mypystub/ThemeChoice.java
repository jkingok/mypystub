package au.id.jking.mypystub;

import android.content.Context;
import android.content.SharedPreferences;
import androidx.appcompat.app.AppCompatDelegate;

/**
 * Setup's Android theme choice: Toga's Material 3 theme, light or dark.
 *
 * "system" follows the system's dark mode, "light" is always light and "dark"
 * always dark. They are AppCompat's night modes, which override the Activity's
 * configuration, so Toga's App.dark_mode and web views agree with what is
 * shown, and the theme (Theme.Material3.DayNight) itself is unchanged.
 *
 * The choice is kept in SharedPreferences, because it must be read when the
 * process starts (ThemeChoiceInitializer), before the first Activity, and so
 * before Python runs.
 */
public final class ThemeChoice {
    public static final String SYSTEM = "system";
    public static final String LIGHT = "light";
    public static final String DARK = "dark";

    private static final String PREFERENCES = "mypystub";
    private static final String KEY = "android_theme";

    private ThemeChoice() {}

    private static SharedPreferences preferences(Context context) {
        return context.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE);
    }

    private static int nightMode(String choice) {
        if (LIGHT.equals(choice)) {
            return AppCompatDelegate.MODE_NIGHT_NO;
        }
        if (DARK.equals(choice)) {
            return AppCompatDelegate.MODE_NIGHT_YES;
        }
        return AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM;
    }

    /** The saved choice: "system" unless another known one was saved. */
    public static String get(Context context) {
        String choice = preferences(context).getString(KEY, SYSTEM);
        return LIGHT.equals(choice) || DARK.equals(choice) ? choice : SYSTEM;
    }

    /** At process start, before any Activity: the saved night mode. */
    public static void install(Context context) {
        AppCompatDelegate.setDefaultNightMode(nightMode(get(context)));
    }

    /**
     * Save `choice` and show it now. Where it changes what is shown, AppCompat
     * makes the Activity again, which MyPyStub builds its UI into.
     */
    public static void set(Context context, String choice) {
        if (!SYSTEM.equals(choice) && !LIGHT.equals(choice) && !DARK.equals(choice)) {
            throw new IllegalArgumentException("Unknown theme: " + choice);
        }
        preferences(context).edit().putString(KEY, choice).commit();
        AppCompatDelegate.setDefaultNightMode(nightMode(choice));
    }
}
