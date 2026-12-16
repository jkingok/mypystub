import asyncio
from tatogalib import system
from tatogalib.ui.window import TaGui
import toga
from toga.style import Pack
from toga.style.pack import COLUMN, ROW


class EditorGui(TaGui):

    def __init__(self, app, parentGui, title, file_path, **kwargs):
        super().__init__(app, parentGui, title, **kwargs)
        self.file_path = file_path
        self.ml_text = None
        self.unsaved_changes = False
        self.undoing = False
        self.undo_buffer = []
        self.menu_group = None
        self.window.on_close = self.window_close_handler
    # __init__

    def build_gui(self):
        # change the options menu
        if system.get_platform() in ("android", "iOS"):
            self.app.commands.clear()
            self.menu_group = toga.Group.COMMANDS
        else:
            self.menu_group = toga.Group(text="Editor", order=110)
        cmdUndo = toga.Command(
            self.handle_btn_undo,
            text="Undo",
            group=self.menu_group,
            order=5,
        )
        self.app.commands.add(cmdUndo)
        cmdRegenerate = toga.Command(
            self.handle_btn_regenerate,
            text="Re-generate line numbers",
            group=self.menu_group,
            order=5,
        )
        self.app.commands.add(cmdRegenerate)
        cmdSave = toga.Command(
            self.handle_btn_save,
            text="Save",
            group=self.menu_group,
            order=10,
        )
        self.app.commands.add(cmdSave)
        cmdClose = toga.Command(
            self.handle_btn_close,
            text="Close",
            group=self.menu_group,
            order=20,
        )
        self.app.commands.add(cmdClose)
        # create box for content
        main_box = toga.Box(style=Pack(direction=COLUMN, flex=1))
        if self.file_path is not None:
         # read script_file
            f = open(self.file_path, "rt")
            text = f.read()
            f.close()
        scroller = toga.ScrollContainer(horizontal=True, vertical=True, style=Pack(flex=1))
        content_box = toga.Box(style=Pack(direction=ROW, flex=1))
        self.ml_numbers = toga.MultilineTextInput(
            readonly=True,
            style=Pack(
                width=60,
                font_family="monospace",
                font_size=10
            )
        )
        content_box.add(self.ml_numbers)
        self.ml_text = toga.MultilineTextInput(
            style=Pack(
                flex=1, width=2000,
                font_family="monospace",
                font_size=10
            ), 
            on_change=self.on_text_change
        )
        self.ml_text.value = text  # initialize undo buffer
        self.unsaved_changes = False
        lines = text.count('\n')
        if lines < 20:
            lines = 20
        self.ml_text.style.height = int(lines * 14 * 2)
        content_box.add(self.ml_text)
        scroller.content = content_box
        main_box.add(scroller)
        self.regenerate_numbers(lines)

        # button bar
        button_box = toga.Box(
            style=Pack(direction=ROW, margin=(5, 0, 0, 0))
        )  # top, right, bottom and left margin
        button_box.add(toga.Label("", style=Pack(flex=1)))
        button_box.add(toga.Button("Save", 
            style=Pack(flex=1),
            on_press=self.handle_btn_save))
        button_box.add(toga.Button("Close", 
            style=Pack(flex=1),
            on_press=self.handle_btn_close))
        button_box.add(toga.Label("", style=Pack(flex=1)))
        main_box.add(button_box)
        return main_box
    # build_gui

    async def handle_btn_close(self, widget):
        if self.unsaved_changes:
            _title = "Unsaved changes"
            _msg = "There are unsaved changes. Do you want to close anyway?"
            _close = await question_dialog(self, _title, _msg)
            if not _close:
                return False
        self.menu_cleanup()
        self.close()
        return True
    # handle_btn_close

    def handle_btn_regenerate(self, widget):
        self.regenerate_numbers()
    # handle_btn_regenerate

    async def handle_btn_save(self, widget):
        try:
            f = open(self.file_path, "wt")
            f.write(self.ml_text.value)
            f.close()
            self.unsaved_changes = False
            await info_dialog(self, "Info", "File saved successfully.")
        except Exception as e:
            await info_dialog(self, "Error",  str(e))
    # handle_btn_save

    def handle_btn_undo(self, widget):
        if len(self.undo_buffer) == 0:
            return
        self.undoing = True
        self.ml_text.value = self.undo_buffer.pop(0)
    # handle_btn_undo

    def regenerate_numbers(self, line_count=None):
        if line_count is None:
            line_count = self.ml_text.value.count('\n')
        self.ml_numbers.style.height = self.ml_text.style.height
        text = ""
        for nr in range(1, line_count+1):
            text += f"{nr}\n"
        self.ml_numbers.value = text
    # regenerate_numbers

    def on_text_change(self, widget):
        self.unsaved_changes = True
        if not self.undoing:
            self.undo_buffer.insert(0, self.ml_text.value)
        if len(self.undo_buffer) > 20:
            self.undo_buffer.pop(20)
        self.undoing = False
    # on_text_change

    def menu_cleanup(self):
        if system.get_platform() == "windows":
            for cmd in self.app.commands:
                if cmd.group == self.menu_group:
                    self.app.commands.discard(cmd)
    # menu_cleanup

    async def window_close_handler(self, window):
        return await self.handle_btn_close(window)
    # window_close_handler
# EditorGui


def show_gui(file_path, parent_gui=None):
    if parent_gui is None:
        parent_gui = toga.App.app
    # show gui
    width = int(parent_gui.window.size[0]*0.9)
    height = int(parent_gui.window.size[1]*0.9)
    mygui = EditorGui(
        toga.App.app, parent_gui, f"Edit file {file_path.name}", file_path,
        size=(width, height)
    )
    mygui.show()
# show_gui


async def confirm_dialog(parent_gui, title="", message=""):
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
    task = asyncio.create_task(parent_gui.window.dialog(dialog))
# info_dialog_sync


async def question_dialog(parent_gui, title="", message=""):
    dialog = toga.QuestionDialog(title, message)
    confirm = await parent_gui.window.dialog(dialog)
    return confirm
# question_dialog