from ... import system


class UriFileBrowser:
    def __init__(self, fnLog=None):
        """
        Creates a UriFileBrowser which allows to browse for files and folders

        :param callable fnLog: The callable which is called from the log method
            It expects a string parameter
        """
        self._fnlog = fnLog  # for logging to user code
        plat = system.get_platform()
        if plat == "android":
            from .android import UriFileBrowserImpl
        elif plat == "iOS":
            from .ios import UriFileBrowserImpl
        elif plat in ("windows", "linux", "macOS"):
            from .desktop import UriFileBrowserImpl
        else:
            raise NotImplementedError(
                f"UriFileBrowser is not implemented for {plat}"
            )
        self._impl = UriFileBrowserImpl(self)
    # __init__

    async def open_file_dialog(
        self, title, initial_uri=None, file_types=None, multiselect=False
    ):
        """
        Opens an open file dialog and returns the chosen files as a list of URI-strings.
        Returns [] if nothing has been chosen

        :param str title: The title is ignored on Android
        :param initial_uri: The initial location shown in the file chooser.
            On Android, this must be a content URI-string.
            On desktops, it must be a file URI-string
        :type initial_uri: str or None
        :param file_types: The file types allowed to select. Must be file extensions e.g.
            ["doc", "pdf"].
        :type file_types: list[str] or None
        :param bool multiselect: If True, then several files can be selected

        :returns: the URI-strings of the selected files
        :rtype: list[str]
        """
        result = await self._impl.open_file_dialog(
            title, initial_uri, file_types, multiselect
        )
        return result
    # open_file_dialog

    async def save_file_dialog(self, title, suggested_filename, file_types=None):
        """
        Opens a file save dialog and returns the chosen file as a URI-string.
        Returns None if nothing has been chosen

        :param str title: The title for the dialog
            On Android, this is ignored
        :param str suggested_filename: The filename to suggest
        :param file_types: The file types allowed to select. Must be file extensions e.g.
            ["doc", "pdf"].
        :type file_types: list[str] or None

        :returns: the URI-string of the selected file or None
        :rtype: str or None
        """
        result = await self._impl.save_file_dialog(
            title, suggested_filename, file_types
        )
        return result
    # save_file_dialog

    async def select_folder_dialog(self, title, initial_uri=None):
        """
        Opens a select folder dialog and returns the chosen folder as a URI-string.
        Returns None if nothing has been chosen

        :param str title: The title is ignored on Android
        :param initial_uri: The initial location shown in the file chooser.
            On Android, this must be a content URI-string.
            On desktops, it must be a file URI-string
        :type initial_uri: str or None

        :returns: the URI-string of the selected folder
        :rtype: str or None
        """
        result = await self._impl.select_folder_dialog(title, initial_uri)
        return result
    # select_folder_dialog

    def log(self, message):
        """
        Logs a message to the user code if fnLog was passed to the constructor

        :param str message: The message to be logged
        """
        if self._fnlog is not None:
            self._fnlog(message)
    # log

# UriFileBrowser


version = "1.0.1"
version_date = "2023-05-23 - 2026-11-30"
