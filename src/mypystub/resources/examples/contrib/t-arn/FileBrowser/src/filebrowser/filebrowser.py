from filebrowser import editorgui

import asyncio
from datetime import datetime
import re
import shutil
from time import localtime, strftime
import zipfile

import toga
from toga.style import Pack
from toga.style.pack import COLUMN, ROW
import os
from pathlib import Path
from tatogalib import system
from tatogalib.ui.window import TaGui
from tatogalib.uri_io.urifilebrowser import UriFileBrowser
from tatogalib.uri_io.urifile import UriFile


_label_style    = Pack(flex=1, font_weight="bold")
_value_style    = Pack(flex=1, margin_bottom=15)
_switch_style   = Pack(flex=1, font_weight="bold", margin_bottom=15)
_flex_style     = Pack(flex=1)
_button_style   = Pack(flex=1)
_path_font_size = 12
if system.get_platform() == "windows":
    _button_style  = Pack(font_size=12, font_weight="normal")
    _path_font_size = 10


class FileBrowser(TaGui):
    """
    Window for browsing folders and files
    """
    def __init__(self, app, parentGui, title, initial_folder=None,
                 root_folder=None, case_sensitive_sort=False, edit_mode=False, **kwargs):
        """
        Creates a new FileBrowser.

        :param app: The current App object
        :param parentGui: The toga.Window which is the parent of this GUI
        :param str title: The title for this window
        :param str initial_folder: The folder where to start the browsing
        :param str root_folder: When set, browsing is restricted to root_folder and below
        :param bool case_sensitive_sort: Whether to sort with case sensitivity
        :param edit_mode: Set to True to manage the files and folders
        :param kwargs: Additional Window keywords, like size or position
        """
        self._app_folder = str(Path(__file__).parent)
        self.main_box = None
        self._sort_func = None
        self._result_future = None
        self._chosen_entry = None
        self._dl_files = None
        self._path_label = None
        self._select_mode = None
        self._edit_mode = False
        self._filter_regex = ".*"
        self.menu_group = None
        # add on_close to kwargs
        if system.get_platform() in ("windows"):
            kwargs["on_close"] = self.window_close_handler
        super().__init__(app, parentGui, title, **kwargs)
        self._initial_folder = initial_folder
        self._root_folder = root_folder if root_folder is not None else ""
        self._edit_mode = edit_mode
        if not case_sensitive_sort:
            self._sort_func = str.casefold
        if self._initial_folder is None:
            self._initial_folder = str(app.paths.data)
        if not self._initial_folder.endswith(os.sep):
            self._initial_folder += os.sep
        if not os.path.exists(self._initial_folder):
            raise FileNotFoundError("FileBrowser: Folder does not exist: " + self._initial_folder)
        if not self._root_folder == "" and not os.path.exists(self._root_folder):
            raise FileNotFoundError("FileBrowser: Folder does not exist: " + self._root_folder)
    # __init__

    def build_gui(self):
        # remove commands and toolbar
        if system.get_platform() in ("android", "iOS"):
            self.app.commands.clear()
            self.menu_group = toga.Group.COMMANDS
            cmdBack = toga.Command(
                self._handle_ok_button,
                text="Close",
                group=self.menu_group,
                order=10,
            )
            self.app.commands.add(cmdBack)
        else:
            self.menu_group = toga.Group(text="FileBrowser", order=100)

        # create box for content
        self.main_box = toga.Box(style=Pack(direction=COLUMN, margin=5))
        self._path_label = toga.MultilineTextInput(
            value=self._initial_folder, readonly=True, 
            style=Pack(height="80", font_size=_path_font_size)
        )
        if system.get_platform() == "android":
            self._path_label._impl.native.setTextIsSelectable(True)
            self._path_label._impl.native.setKeyListener(None)
        self.main_box.add(self._path_label)
        self._dl_files = toga.DetailedList(
            style=Pack(flex=1), 
            accessors=["title", "subtitle", "icon"],
            on_select=self._handle_entry_select
        )
        self.main_box.add(self._dl_files)
        self._chosen_entry = toga.TextInput(style=Pack(height="60"))
        self.main_box.add(self._chosen_entry)

        # commands
        if self._edit_mode:
            cmdShowDataFolder = toga.Command(
                self._handle_show_data_folder,
                text="Show data folder",
                group=self.menu_group,
                order=15,
            )
            self.app.commands.add(cmdShowDataFolder)
            cmdShowCacheFolder = toga.Command(
                self._handle_show_cache_folder,
                text="Show cache folder",
                group=self.menu_group,
                order=17,
            )
            self.app.commands.add(cmdShowCacheFolder)
            cmdCreateFolder = toga.Command(
                self._handle_create_folder,
                text="Create folder",
                group=self.menu_group,
                order=20,
            )
            self.app.commands.add(cmdCreateFolder)
            cmdCreateFile = toga.Command(
                self._handle_create_file,
                text="Create file",
                group=self.menu_group,
                order=30,
            )
            self.app.commands.add(cmdCreateFile)
            cmdCreateCustomScript = toga.Command(
                self._handle_create_custom_script,
                text="Create new custom script",
                group=self.menu_group,
                order=35,
            )
            # deactivated for MyPyStub
            # self.app.commands.add(cmdCreateCustomScript)
            cmdEditFile = toga.Command(
                self._handle_edit_file,
                text="Edit file",
                group=self.menu_group,
                order=40,
            )
            self.app.commands.add(cmdEditFile)
            cmdDelete = toga.Command(
                self._handle_delete,
                text="Delete file or folder",
                group=self.menu_group,
                order=50,
            )
            self.app.commands.add(cmdDelete)
            cmdZip = toga.Command(
                self._handle_export,
                text="Export file or folder to ZIP",
                group=self.menu_group,
                order=60,
            )
            self.app.commands.add(cmdZip)
            cmdZipExtract = toga.Command(
                self._handle_import,
                text="Import data from ZIP",
                group=self.menu_group,
                order=70,
            )
            self.app.commands.add(cmdZipExtract)
            cmdCopy2app = toga.Command(
                self._handle_copy_to_app,
                text="Copy file to app",
                group=self.menu_group,
                order=80,
            )
            self.app.commands.add(cmdCopy2app)
            cmdCopyFromApp = toga.Command(
                self._handle_copy_from_app,
                text="Copy file from app",
                group=self.menu_group,
                order=90,
            )
            self.app.commands.add(cmdCopyFromApp)


            box_buttons = toga.Box(style=Pack(direction=ROW, margin=(5, 0, 0, 0)))  # top, right, bottom and left margin
            box_buttons.add(toga.Label("", style=Pack(flex=1)))
            box_buttons.add(toga.Button(
                "Close", 
                style=_button_style,
                on_press=self._handle_ok_button
            ))
            box_buttons.add(toga.Label("", style=Pack(flex=1)))
            self.main_box.add(box_buttons)
        else:
            box_buttons = toga.Box(style=Pack(direction=ROW, margin=(5, 0, 0, 0)))  # top, right, bottom and left margin
            box_buttons.add(toga.Label("", style=Pack(flex=1)))
            box_buttons.add(toga.Button(
                "  OK  ", 
                style=_button_style,
                on_press=self._handle_ok_button
            ))
            box_buttons.add(toga.Label("", style=Pack(flex=1)))
            self.main_box.add(box_buttons)
        return self.main_box
    # build_gui

    async def _confirm_file_creation(self, path):
        if not path.exists():
            return True
        _title = "Overwrite file?"
        _msg = "The file already exists. Do you want to overwrite the file?"

        confirm = await question_dialog(self, _title, _msg)
        return confirm
    # _confirm_file_creation

    def get_timestamp(self):
        dt = datetime.now()
        return dt.strftime("%Y-%m-%d_%H-%M-%S")
    # get_timestamp

    async def _handle_copy_from_app(self, widget):
        _name = self._chosen_entry.value.strip()
        if _name == "":
            await info_dialog(self, "Info", "Choose the file to copy")
            return
        initial = ""
        if system.get_platform() == "android":
            initial = "content://com.android.providers.downloads.documents"
        fb = UriFileBrowser()
        uristring = await fb.save_file_dialog(
            "Choose the target file",
            suggested_filename=_name
        )
        if uristring is None:
            return
        try:
            source_dir = Path(self._path_label.value)
            source_file = source_dir / _name
            
            buffer = None
            urifile = UriFile(uristring)
            uos = urifile.open("wb")
            f = open(source_file, "rb")
            while True:
                buffer = f.read(4096)
                if len(buffer) > 0:
                    uos.write(buffer)
                if len(buffer) < 4096:
                    break
            uos.flush()
            uos.close()
            uos = None
            f.close()
            f = None
            self.refresh()
            msg = f"File {_name} succesfully copied"
            await info_dialog(self, "Info",  msg)
        except Exception as ex:
            print(str(ex) + "\n")
            if uos is not None:
                uos.flush()
                uos.close()
            urifile.unlink()
            if f is not None:
                f.close()
            await info_dialog(self, "Error",  str(ex))
    # _handle_copy_from_app

    async def _handle_copy_to_app(self, widget):
        fb = UriFileBrowser()
        urilist = await fb.open_file_dialog(
            "Choose the source file",
        )
        if len(urilist) == 0:
            return
        try:
            urifile = UriFile(urilist[0])
            targetdir = Path(self._path_label.value)
            
            buffer = None
            target_file = targetdir / urifile.name
            overwrite = await self._confirm_file_creation(target_file)
            if not overwrite:
                return
            uis = urifile.open("rb")
            f = open(target_file, "wb")
            while True:
                buffer = uis.read(4096)
                if len(buffer) > 0:
                    f.write(buffer)
                if len(buffer) < 4096:
                    break
            uis.close()
            uis = None
            f.flush()
            f.close()
            f = None
            self.refresh()
            msg = f"File {urifile.name} succesfully copied"
            await info_dialog(self, "Info",  msg)
        except Exception as ex:
            print(str(ex) + "\n")
            if uis is not None:
                uis.close()
            if f is not None:
                f.flush()
                f.close()
            os.remove(target_file)
            target_file = None
            await info_dialog(self, "Error",  str(ex))
    # _handle_copy_to_app

    async def _handle_create_custom_script(self, widget):
        _name = self._chosen_entry.value.strip()
        pattern = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*\.[pP][yY]$")
        match = pattern.fullmatch(_name)
        if _name == "" or match is None:
            await info_dialog(self, "Info", "Enter the name for the new custom script (with extension .py). The name may only consist of 'a-z', 'A-Z', '0-9' and _")
            return
        try:
            template = open(G.app_path / "resources/custom_script_template.py", mode="rt")
            lines = template.readlines()
            template.close()
            text = "".join(lines)
            text = text.replace("{name}", str(Path(_name).stem))
            _p = Path(self._path_label.value + _name)
            confirm = await self._confirm_file_creation(_p)
            if not confirm:
                return
            scriptfile = open(_p, mode="wt")
            scriptfile.write(text)
            scriptfile.close()
            self.refresh()
        except Exception as e:
            await info_dialog(self, "Error",  str(e))
    # _handle_create_custom_script

    async def _handle_create_file(self, widget):
        _name = self._chosen_entry.value.strip()
        if _name == "":
            await info_dialog(self, "Info", "Enter the name for the new file")
            return
        try:
            _p = Path(self._path_label.value + _name)
            confirm = await self._confirm_file_creation(_p)
            if not confirm:
                return
            if _p.exists():
                os.remove(_p)
            _p.touch()
            self.refresh()
        except Exception as e:
            await info_dialog(self, "Error",  str(e))
    # _handle_create_file

    def _handle_create_folder(self, widget):
        _name = self._chosen_entry.value.strip()
        if _name == "":
            info_dialog_sync(self, "Info", "Enter the name for the new folder")
            return
        try:
            _p = Path(self._path_label.value + _name)
            os.makedirs(_p, exist_ok=True)
            self.refresh()
        except Exception as e:
            info_dialog_sync(self, "Error",  str(e))
    # _handle_create_folder

    async def _handle_delete(self, widget):
        _path = Path(self._path_label.value + self._chosen_entry.value)
        if not _path.exists():
            await info_dialog(self, "Error", "File does not exist: " + str(_path))
            return
        _isRoot = _path.samefile(Path(self._initial_folder))
        if _isRoot:
            await info_dialog(self, "Error", "The home folder may not be deleted.")
            return
        _titel = "Delete File?"
        _msg = "Do you really want to delete this file? " + self._chosen_entry.value
        if _path.is_dir():
            _titel = "Delete Folder?"
            _msg  = "All files of this folders will be deleted as well as all sub folders with "
            _msg += "all therein contained files!\n\n"
            _msg += "Do you really want to delete this folder?"
        if not await question_dialog(self, _titel, _msg):
            return
        print("deleting file/dir ...")
        try:
            if _path.is_file():
                os.remove(_path)
                self.refresh()
            else:
                shutil.rmtree(_path)
                self._path_label.value = str(_path.parent.absolute()) + os.sep
                self.refresh()
        except Exception as e:
            await info_dialog(self, "Error",  str(e))
    # _handle_delete

    async def _handle_edit_file(self, widget):
        _path = Path(self._path_label.value + self._chosen_entry.value)
        if not _path.is_file():
            await info_dialog(self, "Error", "File does not exist: " + str(_path))
            return
        editorgui.show_gui(_path, parent_gui=self)
    # _handle_edit_file

    async def _handle_entry_select(self, widget):
        row = widget.selection
        if row is None:
            pass
        elif row.isDir:
            _dir = self._path_label.value + row.title
            self._path_label.value = os.path.normpath(_dir) + os.sep
            self.refresh()
        else:
            self._chosen_entry.value = row.title
            if self._edit_mode is False:
                self._handle_ok_button(None)
    # _handle_entry_select

    async def _handle_export(self, widget):
        def zipdir(path, ziph):
            # ziph is zipfile handle
            basedir = str(Path(path).parent)
            for root, dirs, files in os.walk(path):
                for file in files:
                    _file = os.path.join(root, file)
                    ziph.write(_file, arcname=_file[len(basedir)+1:],
                        compress_type=zipfile.ZIP_DEFLATED, compresslevel=6
                    )
        # zipdir
        
        _path = Path(self._path_label.value + self._chosen_entry.value.strip())
        if not _path.exists():
            await info_dialog(self, "Error", "File does not exist: " + str(_path))
            return
        # choose target file
        fb = UriFileBrowser()
        initial = "content://com.android.providers.downloads.documents"
        filename = f"backup_{self.get_timestamp()}.zip"
        uristring = await fb.save_file_dialog(
            "Choose the target ZIP file",
            file_types=["zip"],
            suggested_filename=filename
        )
        print(f"Chosen ZIP: {str(uristring)}")
        if uristring is None:
            return
        uri_outstream = None
        try:
            msg = ""
            urifile = UriFile(uristring)
            uri_outstream = urifile.open("wb")
            with zipfile.ZipFile(uri_outstream, mode="w") as myzip:
                if _path.is_dir():
                    print(f"ZIPing folder {str(_path)}")
                    msg = "Folder zipped successfully"
                    zipdir(_path, myzip)
                else:
                    strpath = str(_path)
                    # entryname = strpath[len(self._initial_folder):]
                    entryname = self._chosen_entry.value.strip()
                    print(f"ZIPing file {strpath}")
                    msg = "File zipped successfully"
                    myzip.write(strpath, arcname=entryname,
                        compress_type=zipfile.ZIP_DEFLATED, compresslevel=6
                    )
            uri_outstream.close()
            self._chosen_entry.value = ""
            await info_dialog(self, "Info", msg)
        except Exception as e:
            print(str(e))
            if uri_outstream is not None:
                uri_outstream.close()
            await info_dialog(self, "Error",  str(e))
    # _handle_export

    async def _handle_import(self, widget):
        fb = UriFileBrowser()
        urilist = await fb.open_file_dialog(
            "Choose the source ZIP file",
            file_types=["zip"],
        )
        if len(urilist) == 0:
            return
        try:
            urifile = UriFile(urilist[0])
            uri_instream = urifile.open("rb")
            targetdir = Path(self._path_label.value)
            overwrite = None
            
            with zipfile.ZipFile(uri_instream) as myzip:
                for info in myzip.infolist():
                    target = targetdir / info.filename
                    if info.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    if target.exists() and overwrite is None:
                        _title = "Overwrite file(s)?"
                        _msg = f"The file {target.name} already exists. "
                        _msg += "Do you want to overwrite this file and all "
                        _msg += "other existing files?"
                        overwrite = await question_dialog(self, _title, _msg)
                        if not overwrite:
                            break
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with myzip.open(info) as source, target.open("wb") as outfile:
                        outfile.write(source.read())
            uri_instream.close()
            self.refresh()
            if overwrite is False:
                await info_dialog(self, "Info", "ZIP data import aborted")
            else:
                await info_dialog(self, "Info", "ZIP data imported successfully")
        except Exception as e:
            print(str(e))
            if uri_instream is not None:
                uri_instream.close()
            await info_dialog(self, "Error",  str(e))
    # _handle_import

    def _handle_ok_button(self, widget):
        self.menu_cleanup()
        if self._edit_mode:
            self.close()
        else:
            self._result_future.set_result(str(self._path_label.value) + str(self._chosen_entry.value))
    # _handle_ok_button

    def _handle_show_cache_folder(self, widget):
        self._initial_folder = str(self.app.paths.cache) + os.sep
        if system.get_platform() in ("android","iOS"):
            self._root_folder = str(self.app.paths.cache.parent)
        self._path_label.value = self._initial_folder
        self.refresh()
    # _handle_show_cache_folder

    def _handle_show_data_folder(self, widget):
        self._initial_folder = str(self.app.paths.data) + os.sep
        if system.get_platform() == "android":
            self._root_folder = str(self.app.paths.data.parent.parent)
        if system.get_platform() == "iOS":
            self._root_folder = str(self.app.paths.data)
        self._path_label.value = self._initial_folder
        self.refresh()
    # _handle_show_data_folder

    def _get_entries(self, path):
        folders = []
        files = []
        pattern = re.compile(self._filter_regex)
        try:
            _all = os.scandir(path)
            for e in _all:
                modtime = strftime("%Y-%m-%d  %H:%M:%S", localtime(e.stat().st_mtime))
                if e.is_dir():
                    if e.name == "__pycache__":
                        continue
                    folders.append({
                        "icon": self.get_icon(True),
                        "title": e.name, 
                        "subtitle": f"{modtime}", 
                        "isDir": True
                    })
                if e.is_file():
                    match = pattern.fullmatch(e.name)
                    if match is None:
                        continue
                    files.append({
                        "icon": self.get_icon(False),
                        "title": e.name, 
                        "subtitle": f"{modtime}    {e.stat().st_size}",
                        "isDir": False
                    })
            folders = sorted(
                folders, key=lambda x: x["title"].casefold()
            )  # sort by name, case-insensitive
            _p = Path(path)
            _isRoot = _p.samefile(Path(self._root_folder))
            if not _isRoot:
                folders.insert(0, {
                    "icon": self.get_icon(True),
                    "title": "..", 
                    "subtitle": f"", 
                    "isDir": True
                })
            files = sorted(
                files, key=lambda x: x["title"].casefold()
            )  # sort by name, case-insensitive
            return folders + files
        except Exception as e:
            print(str(e))
            info_dialog_sync(self, "Error",  str(e))
            return None
    # _get_entries

    def get_icon(self, is_dir):
        if is_dir:
            icon = toga.Icon(f"{self._app_folder}/folder-128.png")
        else:
            icon = toga.Icon(f"{self._app_folder}/document-128.png")
        return icon
    # get_icon

    def manage_files(self):
        self.show()
        self.refresh()
    # manage_files

    def refresh(self):
        _data = self._get_entries(self._path_label.value)
        if _data is not None:
            self._dl_files.data = _data
            if system.get_platform() == "windows":
                self._dl_files._impl._set_selection(-1)  # deselect all
            self._chosen_entry.value = ""
    # refresh

    async def select_file(self, filter_regex=r"^.*$"):
        self._filter_regex = filter_regex
        self._select_mode = "file"
        self.show()
        self.refresh()
        self._result_future = asyncio.Future()
        await self._result_future
        self.close()
        return self._result_future.result()
    # select_file

    def _stream_copy(self, instream, outstream):
        """
        Copies instream to outstream and closes both streams
        """
        buffer = None
        while True:
            buffer = instream.read(4096)
            if len(buffer) > 0:
                outstream.write(buffer)
            if len(buffer) < 4096:
                break
        instream.close()
        instream = None
        outstream.flush()
        outstream.close()
        outstream = None
    # _stream_copy

    def menu_cleanup(self):
        if system.get_platform() == "windows":
            for cmd in self.app.commands:
                if cmd.group == self.menu_group:
                    self.app.commands.discard(cmd)
    # menu_cleanup

    def window_close_handler(self, window):
        self.menu_cleanup
        # handle future when window was closed by the user
        if not self._edit_mode:
            if not self._result_future.done():
                self._result_future.set_result(None)
        return True
    # window_close_handler
# FileBrowser


async def confirm_dialog(parent_gui, title="", message=""):
    """ Returns True on OK, else False """
    dialog = toga.ConfirmDialog(title, message)
    confirm = await parent_gui.window.dialog(dialog)
    return confirm
# confirm_dialog


async def info_dialog(parent_gui, title="", message=""):
    dialog = toga.InfoDialog(title, message)
    await parent_gui.window.dialog(dialog)
# info_dialog


def info_dialog_sync(parent_gui, title="", message=""):
    dialog = toga.InfoDialog(title, message)
    asyncio.create_task(parent_gui.window.dialog(dialog))
# info_dialog_sync


async def question_dialog(parent_gui, title="", message=""):
    """ Returns True on YES, else False """
    dialog = toga.QuestionDialog(title, message)
    confirm = await parent_gui.window.dialog(dialog)
    return confirm
# question_dialog
