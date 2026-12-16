package au.id.jking.mypystub;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;

/**
 * Applies ThemeChoice when the process starts, before the first Activity.
 *
 * A content provider is created before any Activity, and Briefcase's
 * MainActivity can't be changed, so this is the earliest place MyPyStub's own
 * code runs. It serves no data, and isn't exported.
 */
public final class ThemeChoiceInitializer extends ContentProvider {
    @Override
    public boolean onCreate() {
        Context context = getContext();
        if (context != null) {
            ThemeChoice.install(context);
        }
        return true;
    }

    @Override
    public Cursor query(
        Uri uri, String[] projection, String selection, String[] args, String order
    ) {
        return null;
    }

    @Override
    public String getType(Uri uri) {
        return null;
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String selection, String[] args) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] args) {
        return 0;
    }
}
