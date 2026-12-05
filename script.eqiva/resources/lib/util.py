import os

import xbmcaddon
import xbmcgui
import xbmcvfs

MAX_THERMOSTATS = 5


def get_addon_dir():
    return xbmcvfs.translatePath(xbmcaddon.Addon().getAddonInfo("path"))


def get_icon_path(icon):
    return os.path.join(get_addon_dir(), "resources", "assets", "icon_%s.png" % icon)


def get_addon_icon_path():
    return os.path.join(get_addon_dir(), "icon.png")


def create_list_item(label, label2="", icon="info", command=None, notification=None):
    item = xbmcgui.ListItem(label=label, label2=label2)
    item.setArt({"thumb": get_icon_path(icon)})
    item.setProperty("preselect", "False")
    if command:
        item.setProperty("command", "|".join(command))
    if notification:
        item.setProperty("notification", notification)
    return item
