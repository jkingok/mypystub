package au.id.jking.mypystub;

import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.CancellationSignal;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.provider.DocumentsContract.Root;
import android.provider.DocumentsProvider;
import android.webkit.MimeTypeMap;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Locale;

/**
 * Shows the app's documents in the system Files browser and file pickers: its
 * data folder (Toga's paths.data, files/data) by default, or the whole of
 * Context.getFilesDir() when Setup's "Show all folders in Files" is on. Setup
 * saves that switch in SharedPreferences (src/mypystub/android_files_root.py),
 * and it is read each time Files asks. A Files app that is already open keeps
 * what it had read, so Setup says a restart is needed.
 *
 * "root" is always the ID of the folder shown, so a Files app that remembers
 * the root still finds it after the switch changes. Everything else is
 * "root/<path in the files folder>", the same whichever folder is shown, never
 * a raw absolute path, and every ID is checked to stay inside the folder
 * shown. The folder shown, and the data folder, can't be renamed, moved or
 * deleted.
 *
 * Only the flags whose methods are implemented here are advertised: the framework's defaults throw for the rest (search, rename,
 * copy, move), and a file browser that calls one then crashes.
 *
 * Files the app shares out are staged in its cache, in "share/", and get IDs
 * "share/<name>". They are read-only, never listed or
 * searched, and reached only through the URI the app grants with its share
 * intent: the receiving app can open and query them, nothing more.
 */
public class AppDocumentsProvider extends DocumentsProvider {
    /** The one root this provider offers. */
    public static final String ROOT_ID = "documents";
    /** The folder shown: the files folder, or its data folder. */
    public static final String ROOT_DOC_ID = "root";
    /** Toga's data folder, inside the files folder: shown unless all are. */
    public static final String DATA_FOLDER = "data";
    public static final String DATA_DOC_ID = ROOT_DOC_ID + "/" + DATA_FOLDER;
    /** Where Setup keeps the switch (android_files_root.py). */
    public static final String PREFS_NAME = "files_provider";
    public static final String SHOW_ALL_KEY = "show_all_folders";
    /** Shared files' IDs: the app stages them in its cache's "share" folder. */
    public static final String SHARE_PREFIX = "share/";

    /**
     * This install's authority: its application ID plus ".documents", as
     * android:authorities says in pyproject.toml.
     */
    private String authority() {
        return getContext().getPackageName() + ".documents";
    }

    /** The name shown beside the app's icon, so side-by-side installs differ. */
    private String appLabel() {
        Context context = getContext();
        return context.getApplicationInfo().loadLabel(context.getPackageManager()).toString();
    }

    private static final int MAX_SEARCH_RESULTS = 50;

    private static final String[] DEFAULT_ROOT_PROJECTION = new String[]{
        Root.COLUMN_ROOT_ID,
        Root.COLUMN_FLAGS,
        Root.COLUMN_TITLE,
        Root.COLUMN_DOCUMENT_ID,
        Root.COLUMN_ICON,
        Root.COLUMN_MIME_TYPES,
        Root.COLUMN_AVAILABLE_BYTES,
    };

    private static final String[] DEFAULT_DOCUMENT_PROJECTION = new String[]{
        Document.COLUMN_DOCUMENT_ID,
        Document.COLUMN_MIME_TYPE,
        Document.COLUMN_DISPLAY_NAME,
        Document.COLUMN_LAST_MODIFIED,
        Document.COLUMN_FLAGS,
        Document.COLUMN_SIZE,
    };

    // -- Locating files -----------------------------------------------------

    /** Setup's "Show all folders in Files" switch; off unless it was turned on. */
    private boolean showAll() {
        return getContext()
            .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(SHOW_ALL_KEY, false);
    }

    /** The folder IDs are relative to: the app's files folder. */
    private File filesDir() {
        return getContext().getFilesDir();
    }

    /** The folder shown, and the only one reachable: data, or all the files. */
    private File baseDir() {
        File base = showAll() ? filesDir() : new File(filesDir(), DATA_FOLDER);
        if (!base.exists()) {
            base.mkdirs();
        }
        return base;
    }

    /** The folder shown and the data folder stay where they are. */
    private boolean isFixed(String documentId) {
        return ROOT_DOC_ID.equals(documentId) || DATA_DOC_ID.equals(documentId);
    }

    private File shareDir() {
        return new File(getContext().getCacheDir(), "share");
    }

    /** A shared file's ID, or null when the file isn't in the share folder. */
    private String sharedIdFor(File file) {
        File share = shareDir();
        if (!inside(share, file) || inside(file, share)) {
            return null;
        }
        try {
            String path = file.getCanonicalPath();
            return SHARE_PREFIX + path.substring(share.getCanonicalPath().length() + 1);
        } catch (IOException e) {
            return null;
        }
    }

    /** The file for any readable ID: the documents folder, or a shared file. */
    private File readableFile(String documentId) throws FileNotFoundException {
        if (documentId != null && documentId.startsWith(SHARE_PREFIX)) {
            File file = new File(shareDir(), documentId.substring(SHARE_PREFIX.length()));
            if (sharedIdFor(file) == null || !file.isFile()) {
                throw new FileNotFoundException("Not a shared file: " + documentId);
            }
            return file;
        }
        return fileFor(documentId);
    }

    /** The file for a document ID, refusing anything outside the folder shown. */
    private File fileFor(String documentId) throws FileNotFoundException {
        File base = baseDir();
        File file;
        if (ROOT_DOC_ID.equals(documentId)) {
            file = base;
        } else if (documentId != null && documentId.startsWith(ROOT_DOC_ID + "/")) {
            file = new File(filesDir(), documentId.substring(ROOT_DOC_ID.length() + 1));
        } else {
            throw new FileNotFoundException("Unknown document: " + documentId);
        }
        if (!inside(base, file)) {
            throw new FileNotFoundException("Outside the documents folder: " + documentId);
        }
        return file;
    }

    /** The document ID of a file inside the folder shown. */
    private String idFor(File file) throws FileNotFoundException {
        File base = baseDir();
        if (!inside(base, file)) {
            throw new FileNotFoundException("Outside the documents folder: " + file);
        }
        try {
            String path = file.getCanonicalPath();
            if (path.equals(base.getCanonicalPath())) {
                return ROOT_DOC_ID;
            }
            String basePath = filesDir().getCanonicalPath();
            if (path.startsWith(basePath + File.separator)) {
                return ROOT_DOC_ID + "/" + path.substring(basePath.length() + 1);
            }
        } catch (IOException e) {
            throw new FileNotFoundException(e.getMessage());
        }
        throw new FileNotFoundException("Outside the documents folder: " + file);
    }

    private static boolean inside(File base, File file) {
        try {
            String basePath = base.getCanonicalPath();
            String path = file.getCanonicalPath();
            return path.equals(basePath) || path.startsWith(basePath + File.separator);
        } catch (IOException e) {
            return false;
        }
    }

    private void notifyChildrenChanged(File folder) {
        try {
            Uri uri = DocumentsContract.buildChildDocumentsUri(authority(), idFor(folder));
            getContext().getContentResolver().notifyChange(uri, null);
        } catch (FileNotFoundException e) {
            // Outside the folder: nothing of ours to refresh
        }
    }

    // -- Reading --------------------------------------------------------------

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public Cursor queryRoots(String[] projection) throws FileNotFoundException {
        MatrixCursor result = new MatrixCursor(projection != null ? projection : DEFAULT_ROOT_PROJECTION);
        MatrixCursor.RowBuilder row = result.newRow();
        row.add(Root.COLUMN_ROOT_ID, ROOT_ID);
        row.add(Root.COLUMN_DOCUMENT_ID, ROOT_DOC_ID);
        row.add(Root.COLUMN_TITLE, appLabel());
        row.add(Root.COLUMN_FLAGS,
            Root.FLAG_SUPPORTS_CREATE
                | Root.FLAG_SUPPORTS_SEARCH
                | Root.FLAG_SUPPORTS_IS_CHILD
                | Root.FLAG_LOCAL_ONLY);
        // Looked up by name: the generated R class is in the app's namespace,
        // which changes with the bundle, not in this file's package
        row.add(Root.COLUMN_ICON, getContext().getResources().getIdentifier(
            "ic_launcher", "mipmap", getContext().getPackageName()));
        row.add(Root.COLUMN_MIME_TYPES, "*/*");
        row.add(Root.COLUMN_AVAILABLE_BYTES, baseDir().getFreeSpace());
        return result;
    }

    @Override
    public Cursor queryDocument(String documentId, String[] projection) throws FileNotFoundException {
        MatrixCursor result = new MatrixCursor(projection != null ? projection : DEFAULT_DOCUMENT_PROJECTION);
        File file = readableFile(documentId);
        String shared = sharedIdFor(file);
        if (shared != null) {
            // Read-only, and named as it is: no write, delete, rename, copy or move
            MatrixCursor.RowBuilder row = result.newRow();
            row.add(Document.COLUMN_DOCUMENT_ID, shared);
            row.add(Document.COLUMN_DISPLAY_NAME, file.getName());
            row.add(Document.COLUMN_SIZE, file.length());
            row.add(Document.COLUMN_LAST_MODIFIED, file.lastModified());
            row.add(Document.COLUMN_MIME_TYPE, typeFor(file));
            row.add(Document.COLUMN_FLAGS, 0);
        } else {
            includeFile(result, file);
        }
        return result;
    }

    @Override
    public Cursor queryChildDocuments(String parentDocumentId, String[] projection, String sortOrder)
            throws FileNotFoundException {
        MatrixCursor result = new MatrixCursor(projection != null ? projection : DEFAULT_DOCUMENT_PROJECTION);
        File parent = fileFor(parentDocumentId);
        File[] files = parent.listFiles();
        if (files != null) {
            for (File file : files) {
                includeFile(result, file);
            }
        }
        // Lets an open listing refresh when something here changes
        result.setNotificationUri(
            getContext().getContentResolver(),
            DocumentsContract.buildChildDocumentsUri(authority(), parentDocumentId));
        return result;
    }

    @Override
    public Cursor querySearchDocuments(String rootId, String query, String[] projection)
            throws FileNotFoundException {
        MatrixCursor result = new MatrixCursor(projection != null ? projection : DEFAULT_DOCUMENT_PROJECTION);
        String needle = query == null ? "" : query.toLowerCase(Locale.ROOT);
        Deque<File> pending = new ArrayDeque<>();
        pending.add(baseDir());
        while (!pending.isEmpty() && result.getCount() < MAX_SEARCH_RESULTS) {
            File[] files = pending.removeFirst().listFiles();
            if (files == null) {
                continue;
            }
            for (File file : files) {
                if (file.getName().toLowerCase(Locale.ROOT).contains(needle)) {
                    includeFile(result, file);
                    if (result.getCount() >= MAX_SEARCH_RESULTS) {
                        break;
                    }
                }
                if (file.isDirectory()) {
                    pending.add(file);
                }
            }
        }
        return result;
    }

    @Override
    public boolean isChildDocument(String parentDocumentId, String documentId) {
        try {
            File parent = fileFor(parentDocumentId);
            File child = fileFor(documentId);
            return inside(parent, child);
        } catch (FileNotFoundException e) {
            return false;
        }
    }

    @Override
    public ParcelFileDescriptor openDocument(String documentId, String mode, CancellationSignal signal)
            throws FileNotFoundException {
        int accessMode = ParcelFileDescriptor.parseMode(mode);
        if (mode.indexOf('w') < 0) {
            return ParcelFileDescriptor.open(readableFile(documentId), accessMode);
        }
        // Writing: only in the documents folder (shared files are read-only)
        final File file = fileFor(documentId);
        // Written: tell open listings once the writer is done (new size, time)
        try {
            Handler handler = new Handler(Looper.getMainLooper());
            return ParcelFileDescriptor.open(file, accessMode, handler,
                e -> notifyChildrenChanged(file.getParentFile()));
        } catch (IOException e) {
            throw new FileNotFoundException(e.getMessage());
        }
    }

    // -- Writing --------------------------------------------------------------

    @Override
    public String createDocument(String parentDocumentId, String mimeType, String displayName)
            throws FileNotFoundException {
        File parent = fileFor(parentDocumentId);
        File file = freeName(parent, displayName);
        try {
            boolean made = Document.MIME_TYPE_DIR.equals(mimeType) ? file.mkdir() : file.createNewFile();
            if (!made) {
                throw new FileNotFoundException("Couldn't create " + file.getName());
            }
        } catch (IOException e) {
            throw new FileNotFoundException("Couldn't create " + file.getName() + ": " + e.getMessage());
        }
        notifyChildrenChanged(parent);
        return idFor(file);
    }

    @Override
    public String renameDocument(String documentId, String displayName) throws FileNotFoundException {
        File file = fileFor(documentId);
        if (isFixed(documentId)) {
            throw new FileNotFoundException("The documents folder can't be renamed");
        }
        File target = freeName(file.getParentFile(), displayName);
        if (!file.renameTo(target)) {
            throw new FileNotFoundException("Couldn't rename " + file.getName());
        }
        notifyChildrenChanged(file.getParentFile());
        return idFor(target);
    }

    @Override
    public void deleteDocument(String documentId) throws FileNotFoundException {
        if (isFixed(documentId)) {
            throw new FileNotFoundException("The documents folder can't be deleted");
        }
        File file = fileFor(documentId);
        if (!deleteAll(file)) {
            throw new FileNotFoundException("Couldn't delete " + file.getName());
        }
        notifyChildrenChanged(file.getParentFile());
    }

    @Override
    public String copyDocument(String sourceDocumentId, String targetParentDocumentId)
            throws FileNotFoundException {
        File source = fileFor(sourceDocumentId);
        File parent = fileFor(targetParentDocumentId);
        if (inside(source, parent)) {
            throw new FileNotFoundException("Can't copy a folder into itself");
        }
        File target = freeName(parent, source.getName());
        try {
            copyAll(source, target);
        } catch (IOException e) {
            throw new FileNotFoundException("Couldn't copy " + source.getName() + ": " + e.getMessage());
        }
        notifyChildrenChanged(parent);
        return idFor(target);
    }

    @Override
    public String moveDocument(String sourceDocumentId, String sourceParentDocumentId,
            String targetParentDocumentId) throws FileNotFoundException {
        File source = fileFor(sourceDocumentId);
        File parent = fileFor(targetParentDocumentId);
        if (isFixed(sourceDocumentId) || inside(source, parent)) {
            throw new FileNotFoundException("Can't move a folder into itself");
        }
        File target = freeName(parent, source.getName());
        if (!source.renameTo(target)) {
            throw new FileNotFoundException("Couldn't move " + source.getName());
        }
        notifyChildrenChanged(source.getParentFile());
        notifyChildrenChanged(parent);
        return idFor(target);
    }

    // -- Helpers --------------------------------------------------------------

    /** `name` in `parent`, or "name (2).ext", "name (3).ext"... if it is taken. */
    private static File freeName(File parent, String name) throws FileNotFoundException {
        if (name == null || name.isEmpty() || name.contains("/") || name.equals(".") || name.equals("..")) {
            throw new FileNotFoundException("Not a usable name: " + name);
        }
        File file = new File(parent, name);
        int dot = name.lastIndexOf('.');
        String stem = dot > 0 ? name.substring(0, dot) : name;
        String ext = dot > 0 ? name.substring(dot) : "";
        for (int n = 2; file.exists(); n++) {
            file = new File(parent, stem + " (" + n + ")" + ext);
        }
        return file;
    }

    private static boolean deleteAll(File file) {
        File[] children = file.isDirectory() ? file.listFiles() : null;
        if (children != null) {
            for (File child : children) {
                if (!deleteAll(child)) {
                    return false;
                }
            }
        }
        return file.delete();
    }

    private static void copyAll(File source, File target) throws IOException {
        if (source.isDirectory()) {
            if (!target.mkdir()) {
                throw new IOException("Couldn't create " + target.getName());
            }
            File[] children = source.listFiles();
            if (children != null) {
                for (File child : children) {
                    copyAll(child, new File(target, child.getName()));
                }
            }
            return;
        }
        try (InputStream in = new FileInputStream(source); OutputStream out = new FileOutputStream(target)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = in.read(buffer)) > 0) {
                out.write(buffer, 0, read);
            }
        }
    }

    private void includeFile(MatrixCursor result, File file) throws FileNotFoundException {
        MatrixCursor.RowBuilder row = result.newRow();
        String id = idFor(file);
        boolean shown = ROOT_DOC_ID.equals(id);
        row.add(Document.COLUMN_DOCUMENT_ID, id);
        row.add(Document.COLUMN_DISPLAY_NAME, shown ? appLabel() : file.getName());
        row.add(Document.COLUMN_SIZE, file.isDirectory() ? null : file.length());
        row.add(Document.COLUMN_LAST_MODIFIED, file.lastModified());

        int flags = Document.FLAG_SUPPORTS_WRITE;
        if (!isFixed(id)) {
            flags |= Document.FLAG_SUPPORTS_DELETE
                | Document.FLAG_SUPPORTS_RENAME
                | Document.FLAG_SUPPORTS_COPY
                | Document.FLAG_SUPPORTS_MOVE;
        }
        if (file.isDirectory()) {
            row.add(Document.COLUMN_MIME_TYPE, Document.MIME_TYPE_DIR);
            row.add(Document.COLUMN_FLAGS, (flags & ~Document.FLAG_SUPPORTS_WRITE) | Document.FLAG_DIR_SUPPORTS_CREATE);
        } else {
            row.add(Document.COLUMN_MIME_TYPE, typeFor(file));
            row.add(Document.COLUMN_FLAGS, flags);
        }
    }

    private static String typeFor(File file) {
        String name = file.getName();
        int dot = name.lastIndexOf('.');
        if (dot >= 0) {
            String extension = name.substring(dot + 1).toLowerCase(Locale.ROOT);
            if (extension.equals("py") || extension.equals("pyw")) {
                return "text/x-python";
            }
            String mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension);
            if (mime != null) {
                return mime;
            }
        }
        return "application/octet-stream";
    }
}
