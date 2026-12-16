"""
window
======

Module with several handy Python window classes for the toga framework

  Copyright (c) 2020 Tom Arn, www.tanapro.ch

For suggestions and questions:
<sw@tanapro.ch>

This file is distributed under the terms of the MIT license
"""

import copy
from threading import Timer
import toga
from toga.style import Pack
from toga.style.pack import COLUMN, ROW
from .. import system


class TaGui:
    """
    Template class for new GUIs. In the constructor, you can use all keyword arguments from Window or MainWindow
    Derived classes must call super().__init__() and implement the method build_gui()
    build_gui() must return a Widget (typically a Box or a container) which contains all content of the GUI.
    If app.commands are defined in build_gui(), a cascading menu is automatically created on Android and iOS. 
    There is no need to explicitly call make_ios_menu(). In sub-GUIs on Android and iOS, you must clear
    app.commands first, before adding the Commands of the sub-GUI. When the sub-GUI is closed, the app.commands
    of the parent GUI will automatically be restored.
    The window can be shown by calling the show() method of the class
    Example code (works the same for the main GUI and sub GUIs)::

        # in app.py:
        mygui = user_gui.MainGui(
            self, None, "Main GUI", size=(600, 480)  # using None for the parentGui marks the main gui
        )
        mygui.show()

        # in user_gui:
        class MainGui(TaGui):

            def __init__(self, app, parentGui, title, **kwargs):
                super().__init__(app, parentGui, title, **kwargs)
            # __init__

            def build_gui(self) -> toga.Widget:
                # create box for content
                top_box = toga.Box(style=Pack(direction=COLUMN, flex=1))
                top_box.add(toga.Label("Hello"))

                # button bar
                button_box = toga.Box(style=Pack(direction=ROW, margin=(5, 0, 0, 0)))  # top, right, bottom and left margin
                button_box.add(toga.Label("", style=Pack(flex=1)))
                button_box.add(toga.Button("OK", on_press=self.handle_OK_button))
                button_box.add(toga.Label("", style=Pack(flex=1)))
                top_box.add(button_box)
                return top_box
            # build_gui

    Currently supported platforms: windows, android, iOS

    """

    def __init__(self, app, parentGui, title, modal=False, **kwargs):
        """
        Creates a new GUI class

        :param toga.App app: The app object
        :param TaGui parentGui: The parent GUI of this GUI - must inherit from TaGui - Use None for the main window
        :param str title: The title of the window to be created
        :param bool modal: When True, the TaGui will be modal-like (only for sub-GUIs on Windows)
        :param kwargs: All keyword arguments allowed in MainWindow or TaWindow
        """
        self._modal = modal
        self.root_box = None
        self.window = None
        self.app = app
        self.parentGui = parentGui
        self.title = title
        self.parent_commands = None
        self.parent_toolbar = None
        plat = system.get_platform()
        if parentGui is not None and not isinstance(parentGui, TaGui):
            if plat in ("android", "iOS"):
                if type(parentGui).__name__ != "MyPyStubGui":
                    print("Type of parentGui: {}".format(str(type(parentGui))))
                    raise TypeError("parentGui must inherit from TaGui!")
        # create the window
        if parentGui is None:  # main GUI
            self.app.main_window = toga.MainWindow(title=title, **kwargs)
            self.window = self.app.main_window
        else:  # sub GUIs
            if plat in ("windows"):
                self.window = TaWindow(self.parentGui.window, title, modal=modal, **kwargs)
            elif plat in ("android", "iOS"):
                self.window = self.parentGui.window
            else:
                raise NotImplementedError(
                    f"TaGui: unsupported platform {plat}"
                )
        if plat in ("android", "iOS"):
            # save parent commands and toolbar
            self.parent_commands = copy.copy(self.app.commands)
            self.parent_toolbar = copy.copy(self.app.main_window.toolbar)
    # __init__

    def build_gui(self) -> toga.Widget:
        """
        This method must be implemented by the derived class to create the user GUI

        :returns: The root Widget which contains all of the user GUI elements
        :rtype: Typically a Box or some container
        """
        raise NotImplementedError(
            "TaGui: You must implement build_gui() -> Widget in your derived class!"
        )
    # build_gui

    def close(self):
        """
        Closes the current GUI.
        On Android and iOS, it calls parentGui.show() to restore the parent GUI
        with its app.commands and toolbar
        """
        plat = system.get_platform()
        if plat == "windows":
            self.window.close()
        # Restore parent commands and toolbar
        # There is no setter for app.commands, so we use the
        # internal attribute app._commands
        if plat == "android":
            self.app._commands = self.parent_commands
            self.app.main_window._toolbar = self.parent_toolbar
            self.app._impl.native.invalidateOptionsMenu()
            self.parentGui.show()
        if plat == "iOS":
            self.app._commands = self.parent_commands
            self.app.main_window._toolbar = self.parent_toolbar
            self.remove_ios_menu_from_titlebar(self.window)
            self.parentGui.show()
    # close

    def get_scale(self):
        """
        Returns the scale factor of the platform.
        Multiply dp values with this factor to get px values.

        :returns: The scale factor
        :rtype: float
        """
        return self.window.content._impl.dpi_scale
    # get_scale

    def get_topmost(self):
        """
        Gets the TopMost property on the window. This is only 
        implemented for Windows and returns False on all other platforms
        
        :returns: True when window is top most
        """
        if not system.get_platform() == "windows":
            return False
        return self.window._impl.native.TopMost
    # get_topmost

    def get_window_size(self):
        """
        Returns the usable (width, height) of this window in dp

        :returns: The size of the current window
        :rtype: (int, int)
        """
        return self.window.size
    # get_window_size

    def make_ios_menu(self, command_set, title=""):
        """Create a nested UIKit-menu from a Toga-CommandSet.
    
        Groups become sub-menus;Toga-sections are shown as Inline-
        sections. Commands without Action are deactivated.
        """
        from rubicon.objc import ObjCClass, objc_id
        
        _MENU_BLOCKS = []  # Hält die Python-Callbacks am Leben.
        
        UIMenu = ObjCClass("UIMenu")
        UIAction = ObjCClass("UIAction")
    
        commands = [
            item for item in command_set
            if hasattr(item, "action") and hasattr(item, "group")
        ]
    
        # Also add groups without Command, if they are the
        # parent of a used group
        groups = {}
        for command in commands:
            group = command.group
            while group is not None:
                groups[id(group)] = group
                group = group.parent
    
        def make_action(command):
            def callback(_native_action: objc_id) -> None:
                if command.action is not None and command.enabled:
                    # Toga-Command-Handler erhalten den auslösenden Command.
                    command.action()
    
            _MENU_BLOCKS.append(callback)
    
            # UIAction.Attributes.disabled is the bit value 1.
            attributes = 0 if command.action is not None and command.enabled else 1
    
            return UIAction.alloc().initWithTitle_image_identifier_discoverabilityTitle_attributes_state_handler_(
                command.text,
                None,       # optional UIImage
                None,       # identifier
                None,       # discoverabilityTitle
                attributes,
                0,          # UIAction.State.off
                callback,
            )
        # make_action

        def new_menu(title, options, children):
            return UIMenu.menuWithTitle_image_identifier_options_children_(
                title,
                None, # image
                None, # identifier
                options,
                children,
            )
        # new_menu

        def make_group_menu(group):
            entries = []
    
            for command in commands:
                if command.group is group:
                    action = make_action(command)
                    entries.append((
                        getattr(command, "section", 0),
                        getattr(command, "order", 0),
                        command.text,
                        action,
                    ))
    
            for child in groups.values():
                if child.parent is group:
                    submenu = make_group_menu(child)
                    entries.append((
                        getattr(child, "section", 0),
                        getattr(child, "order", 0),
                        child.text,
                        submenu,
                    ))
    
            entries.sort(key=lambda entry: (entry[0], entry[1], entry[2].casefold()))
    
            # render sections within a group as native Inline-menus
            sections = {}
            for section, _order, _label, element in entries:
                sections.setdefault(section, []).append(element)
    
            children = []
            for section in sorted(sections):
                elements = sections[section]
                if len(sections) > 1:
                    children.append(new_menu("", 1, elements))
                else:
                    children.extend(elements)
    
            return new_menu(group.text, 0, children)
        # make_group_menu
    
        # The root contains all groups without parent and also Commands without a group.
        root_entries = []
    
        for command in commands:
            if command.group is None:
                root_entries.append((
                    getattr(command, "section", 0),
                    getattr(command, "order", 0),
                    command.text,
                    make_action(command),
                ))
    
        for group in groups.values():
            if group.parent is None:
                root_entries.append((
                    getattr(group, "section", 0),
                    getattr(group, "order", 0),
                    group.text,
                    make_group_menu(group),
                ))
    
        root_entries.sort(key=lambda entry: (entry[0], entry[1], entry[2].casefold()))
        children = [entry[3] for entry in root_entries]
    
        return new_menu(title, 0, children)
    # make_ios_menu

    def add_ios_menu_to_button(self, toga_button, command_set):
        native_button = toga_button._impl.native
        native_button.setMenu_(self.make_ios_menu(command_set, title="Actions"))
        native_button.setShowsMenuAsPrimaryAction_(True)
    # add_ios_menu_to_button

    def add_ios_menu_to_titlebar(self, main_window, command_set):
        from rubicon.objc import ObjCClass
        
        UIBarButtonItem = ObjCClass("UIBarButtonItem")
    
        # The root object already is the UINavigationController
        navigation_controller = main_window._impl.native.rootViewController
        view_controller = navigation_controller.topViewController
    
        item = UIBarButtonItem.alloc().initWithTitle_style_target_action_(
            "Actions",
            0,      # UIBarButtonItem.Style.plain
            None,
            None,
        )
        item.setMenu_(self.make_ios_menu(command_set, title="Actions"))
    
        view_controller.navigationItem.setRightBarButtonItem_animated_(
            item,
            False,
        )
    
        # Keep a reference for the livetime of the menu item 
        main_window._ios_menu_bar_button_item = item
    # add_ios_menu_to_titlebar

    def remove_ios_menu_from_titlebar(self, main_window):
        navigation_controller = main_window._impl.native.rootViewController
        view_controller = navigation_controller.topViewController
    
        view_controller.navigationItem.setRightBarButtonItem_animated_(
            None,
            False,
        )
    
        main_window._ios_menu_bar_button_item = None
    # remove_ios_menu_from_titlebar

    def set_topmost(self, value:bool) -> None:
        """
        Sets the TopMost property on the window. This is only 
        implemented for Windows and is ignored on all other platforms
        
        :param bool value: True makes the window the top most
        """
        if not system.get_platform() == "windows":
            return
        self.window._impl.native.TopMost = value
    # set_topmost

    def show(self):
        """
        Calls build_gui() and displays the GUI.
        Override build_gui() method in derived classes to implement the user GUI
        """
        if self.root_box is None:
            # print("Calling build_gui()")
            self.root_box = self.build_gui()
        if self.root_box is None:
            raise NotImplementedError(
                "TaGui: You must implement build_gui() -> Widget in your derived class!"
            )
        self.window.content = self.root_box
        # setting app title
        plat = system.get_platform()
        if plat == "android":
            self.app._impl.native.setTitle(self.title)
        if plat == "iOS":
            # If you prefer to have the menu in the app layout,
            # then create a toga.Button and call the method
            # self.add_ios_menu_to_button()
            self.remove_ios_menu_from_titlebar(self.window)
            self.add_ios_menu_to_titlebar(self.window, self.app.commands)
        self.window.show()
    # show

# TaGui


class TaWindow(toga.Window):
    """
    Extension of toga.Window with following features:
    - auto closeable
    - auto centered on parent window
    - topmost setting
    - modal-like to the parent window

    This class is only supported on windows.
    """

    def __init__(
        self,
        parentWindow,
        title,
        size=(200, 200),
        position=None,
        modal=False,
        auto_close_duration=None,
        on_close=None,
    ):
        """
        Creates a new TaWindow.

        :param toga.Window parentWindow: The toga.Window which is the parent of this TaWindow
        :param str title: The title for this window
        :param tuple[int, int] size: The initial size (width, height) in dp of this HtmlWindow
        :param position: The initial position (x, y) of this HtmlWindow. None centers it on parentWindow
        :type position: tuple[int, int] or None
        :param bool modal: When True, window will be modal-like
        :param auto_close_duration: The time in seconds after which this HtmlWindow closes automatically
        :type auto_close_duration: float or None
        :param on_close: The callable that will be called when the user closes the window
        """
        self._timer = None
        self._modal = modal
        self.parentWindow = parentWindow
        self._centerOnParent = False
        self._auto_close_duration = auto_close_duration
        self._user_on_close = on_close
        if position is None:
            position = (100, 100)
            self._centerOnParent = True
        super().__init__(title=title, size=size, position=position)
        if modal:
            self.parentWindow._impl.native.Enabled = False
    # __init__

    def close(self):
        """
        When modal, re-enables the parent window, cancels a possibly 
        active auto-close timer and then closes the window
        """
        if self._modal:
            self.parentWindow._impl.native.Enabled = True
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if not self._closed:
            super().close()
    # close

    def window_close_handler(self, window):
        """
        Cancels a possibly active auto-close timer when the window should close.
        When window is modal, the parent window is re-enabled.

        :returns: True when the window should close, False when it should stay open
        :rtype: bool
        """
        _should_close = True
        try:
            if self._user_on_close is not None:
                _should_close = self._user_on_close(window)
            if _should_close:
                if self._timer is not None:
                    print("cancel timer (on_close)")
                    self._timer.cancel()
                    self._timer = None
            return _should_close
        except:
            if self._modal and _should_close:
                self.parentWindow._impl.native.Enabled = True
            return _should_close
    # window_close_handler

    def show(self):
        """
        Shows the window and sets the parent window as owner
        """
        if self._centerOnParent is True:
            centerOnParent(self.parentWindow, self)
        if self._auto_close_duration is not None:
            self._timer = Timer(self._auto_close_duration, self.close)
            self._timer.start()
        if self._auto_close_duration is not None or self._user_on_close is not None:
            self.on_close = self.window_close_handler
        self._impl.native.Owner = self.parentWindow._impl.native
        super().show()
    # show

# TaWindow


class HtmlWindow(TaWindow):
    """
    Class which shows a TaWindow with html content.
    If no position is passed, the window will center on its parent

    This class is only supported on windows.
    """

    def __init__(
        self,
        parentWindow,
        title,
        html_text,
        size=(200, 200),
        font_size=None,
        position=None,
        auto_close_duration=None,
        on_close=None,
    ):
        """
        Creates a window with a WebView.

        :param toga.Window parentWindow: The toga.Window which is the parent of this HtmlWindow
        :param str title: The title for this window
        :param size: The initial size (width, height) in dip of this HtmlWindow
        :type size: tuple[(int, int)]
        :param str html_text: The html text to display
        :param position: The initial position (x, y) of this HtmlWindow. None centers it on parentWindow
        :type position: tuple[(int, int)] or None
        :param auto_close_duration: The time in seconds after which this HtmlWindow closes automatically
        :type auto_close_duration: float or None
        :param on_close: The callable that will be called when the user closes the window
        """
        self.font_size = font_size
        super().__init__(
            parentWindow,
            title,
            size=size,
            position=position,
            auto_close_duration=auto_close_duration,
            on_close=on_close,
        )
        self._mainBox = toga.Box(style=Pack(direction=COLUMN, margin=5, flex=1))
        self.webView = toga.WebView(style=Pack(flex=1))
        self.webView.set_content("data:text/html,", html_text)
        self._mainBox.add(self.webView)
    # __init__

    def add_ok_button(self):
        """Adds an OK button at the bottom."""
        button_box = toga.Box(
            style=Pack(direction=ROW, margin=(5, 0, 0, 0))
        )  # top, right, bottom and left margin
        button_box.add(toga.Label("", style=Pack(flex=1)))
        if self.font_size is None:
            button_box.add(toga.Button("OK", on_press=self.handle_ok_button))
        else:
            button_box.add(
                toga.Button(
                    "OK",
                    on_press=self.handle_ok_button,
                    style=Pack(font_size=self.font_size),
                )
            )
        button_box.add(toga.Label("", style=Pack(flex=1)))
        self._mainBox.add(button_box)
    # add_ok_button

    def handle_ok_button(self, widget):
        self.close()
    # handle_ok_button

    def show(self):
        self.content = self._mainBox
        super().show()
    # show

# HtmlWindow


def centerOnParent(parent_window, child_window):
    if parent_window is not None:
        _location = parent_window.position
        _parentSize = parent_window.size
        _x = int(_location[0] + (_parentSize[0] - child_window.size[0]) / 2)
        _y = int(_location[1] + (_parentSize[1] - child_window.size[1]) / 2)
        child_window.position = (_x, _y)
# centerOnParent


version = "2.0.0"
version_date = "2020-08-10 - 2026-11-30"
