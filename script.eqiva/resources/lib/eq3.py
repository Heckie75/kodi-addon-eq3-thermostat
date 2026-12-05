import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib.util import (
    MAX_THERMOSTATS,
    create_list_item,
    get_addon_dir,
    get_addon_icon_path,
)


class Eq3Exception(Exception):
    pass


def _parse_status(output):
    if isinstance(output, str):
        output = output.strip()
    if not output:
        raise Eq3Exception

    try:
        devices = json.loads(output) if isinstance(output, str) else output
    except (TypeError, json.JSONDecodeError):
        raise Eq3Exception

    if isinstance(devices, list):
        if not devices:
            raise Eq3Exception
        device = devices[0]
    elif isinstance(devices, dict):
        device = devices
    else:
        raise Eq3Exception

    modes = device.get("mode") or []
    temperature = device.get("temperature") or {}
    vacation = device.get("vacation") or {}

    status = {
        "temp": temperature.get("valueC"),
        "valve": device.get("valve"),
        "auto": "AUTO" in modes,
        "boost": "BOOST" in modes,
        "dst": "DAYLIGHT_SUMMER_TIME" in modes,
        "window": "OPEN_WINDOW" in modes,
        "locked": "LOCKED" in modes,
        "battery": "BATTERY_LOW" in modes,
        "vacation": "VACATION" in modes,
        "until": vacation.get("until"),
        "success": temperature.get("valueC") is not None
    }

    if not status["success"]:
        raise Eq3Exception
    return status


class Eq3:
    def __init__(self):
        self.addon = xbmcaddon.Addon()
        self.addon_dir = get_addon_dir()

    def _exec_eqiva(self, mac, params, progress=None):
        cli_params = []
        if params == ["status"]:
            cli_params = ["--status", "--json", "--log", "INFO"]
        elif len(params) == 2 and params[0] == "temp":
            cli_params = ["--mode", "auto", "--temp", params[1]]
        elif len(params) == 1 and params[0] in ("auto", "manual"):
            cli_params = ["--mode", params[0]]
        elif len(params) == 3 and params[0] == "vacation" and "-" in params[1]:
            date_value, time_value = params[1].split(" ")
            cli_params = ["--vacation", date_value, time_value, params[2]]
        elif len(params) >= 2:
            cli_params = ["--" + params[0]] + params[1:]
        elif params:
            cli_params = ["--" + params[0]]

        command = [
            sys.executable,
            os.path.join(self.addon_dir, "resources", "lib", "eqiva.py"),
            mac
        ]
        command += cli_params
        xbmc.log(
            "script.eqiva subprocess: mac=%s command=%s" % (
                mac, " ".join(command)),
            xbmc.LOGINFO)

        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE)
        while process.poll() is None:
            if progress and progress.iscanceled():
                process.terminate()
                process.communicate()
                raise Eq3Exception
            xbmc.sleep(100)
        out, err = process.communicate()
        stdout = out.decode("utf-8").strip()
        stderr = err.decode("utf-8").strip()
        xbmc.log(
            "script.eqiva subprocess result: mac=%s returncode=%i stdout=%r stderr=%r" % (
                mac, process.returncode, stdout, stderr),
            xbmc.LOGINFO)
        if stderr.startswith("ERROR") or stderr.startswith("WARN"):
            raise Eq3Exception
        return stdout

    def _get_status(self, mac, progress=None):
        return _parse_status(self._exec_eqiva(mac, ["status"], progress))

    def synchronize(self, macs, headings=None):
        if headings is None:
            headings = macs
        heading = " | ".join(headings)
        progress = xbmcgui.DialogProgress()
        progress.create(
            heading=heading,
            message=self.addon.getLocalizedString(32066))
        status = []
        try:
            for index, mac in enumerate(macs):
                progress.update(
                    percent=int(100 * index / len(macs)),
                    message=self.addon.getLocalizedString(32066))
                status.append(self._get_status(mac, progress))
                progress.update(
                    percent=int(100 * (index + 1) / len(macs)),
                    message=self.addon.getLocalizedString(32066))
            return status
        finally:
            progress.close()

    def _format_temperature(self, temperature):
        separator = self.addon.getLocalizedString(32076)
        return ("%.1f" % float(temperature)).replace(".", separator)

    def _format_progress_message(self, params):
        if not params:
            return self.addon.getLocalizedString(32063)

        if len(params) == 1 and params[0] in ("auto", "manual"):
            return "%s \"%s\"" % (
                self.addon.getLocalizedString(32069),
                params[0])

        if params[0] == "temp":
            temperature = self._format_temperature(params[1])
            return "%s %s°C" % (
                self.addon.getLocalizedString(32067),
                temperature)

        if params[0] == "vacation":
            temperature = self._format_temperature(params[2])
            if "-" in params[1]:
                held_until = datetime.strptime(params[1], "%Y-%m-%d %H:%M")
            else:
                held_until = datetime.now() + timedelta(hours=int(params[1]))
                held_until = held_until - timedelta(minutes=held_until.minute % 30)
            return "%s %s°C %s %s" % (
                self.addon.getLocalizedString(32068),
                temperature,
                self.addon.getLocalizedString(32051),
                held_until.strftime("%Y-%m-%d %H:%M"))

        if params[0] == "mode":
            return "%s \"%s\"" % (
                self.addon.getLocalizedString(32069),
                params[1])

        if params[0] == "boost":
            state = params[1] if len(params) > 1 else "on"
            return "%s \"%s\"" % (
                self.addon.getLocalizedString(32070),
                state)

        if params[0] == "lock":
            return "%s \"%s\"" % (
                self.addon.getLocalizedString(32071),
                "on")

        if params[0] == "unlock":
            return "%s \"%s\"" % (
                self.addon.getLocalizedString(32071),
                "off")

        return self.addon.getLocalizedString(32063)

    def select_thermostats(self):
        options = []
        preselect = []
        for i in range(MAX_THERMOSTATS):
            if not self.addon.getSettingBool("dev_enabled_%i" % i):
                continue
            mac = self.addon.getSetting("dev_mac_%i" % i)
            if not mac:
                continue
            name = self.addon.getSetting("dev_alias_%i" % i) or \
                self.addon.getLocalizedString(32054) % (i + 1)
            icon = self.addon.getSetting("dev_icon_%i" % i) or "addon"
            item = create_list_item(name, mac, icon)
            if icon == "addon":
                item.setArt({"icon": get_addon_icon_path(),
                             "thumb": get_addon_icon_path()})
            item.setProperty("rank",
                             str(self.addon.getSettingInt("dev_order_%i" % i) or i + 1))
            options.append(item)

        options.sort(key=lambda item: (
            int(item.getProperty("rank")),
            item.getLabel()))

        preselected_macs = {
            self.addon.getSetting("dev_mac_%i" % i)
            for i in range(MAX_THERMOSTATS)
            if self.addon.getSettingBool("dev_preselect_%i" % i)
        }
        for rank, item in enumerate(options):
            if item.getLabel2() in preselected_macs:
                preselect.append(rank)

        if not options:
            xbmcgui.Dialog().ok(
                heading=self.addon.getLocalizedString(32001),
                message=self.addon.getLocalizedString(32031))
            return None

        selection = xbmcgui.Dialog().multiselect(
            heading=self.addon.getLocalizedString(32006),
            options=options,
            useDetails=True,
            preselect=preselect)
        if not selection:
            return None

        selected = [options[i] for i in selection]
        selected_macs = [item.getLabel2() for item in selected]
        for i in range(MAX_THERMOSTATS):
            mac = self.addon.getSetting("dev_mac_%i" % i)
            self.addon.setSettingBool(
                "dev_preselect_%i" % i,
                mac in selected_macs)
        return selected

    def temperature_menu(self, status):
        options = []
        minimum = float(self.addon.getSetting("temp_min") or "5")
        maximum = float(self.addon.getSetting("temp_max") or "30")
        preselect = 0
        for tenths in range(int(maximum * 10), int(minimum * 10) - 1, -5):
            temperature = tenths / 10.0
            item = create_list_item(
                "%.1f°C" % temperature,
                self.addon.getLocalizedString(32033),
                "temp_%.0f" % tenths)
            item.setProperty("command", "temp|%.1f" % temperature)
            options.append(item)
            if abs(temperature - float(status["temp"])) < 0.001:
                preselect = len(options) - 1

        selection = xbmcgui.Dialog().select(
            heading=self.addon.getLocalizedString(32032),
            list=options,
            useDetails=True,
            preselect=preselect)
        if selection == -1:
            return None
        return options[selection]

    def hold_menu(self, status):
        durations = [1, 2, 3, 4, 6, 9, 12, 24]
        options = []
        for hours in durations:
            item = create_list_item(
                self.addon.getLocalizedString(32035) % hours,
                self.addon.getLocalizedString(32036) % status["temp"],
                "timer",
                notification=self.addon.getLocalizedString(32034))
            item.setProperty("command", "vacation|%i|%.1f" % (hours, status["temp"]))
            options.append(item)

        options.append(create_list_item(
            self.addon.getLocalizedString(32094),
            self.addon.getLocalizedString(32095),
            "timer",
            notification=self.addon.getLocalizedString(32034)))

        selection = xbmcgui.Dialog().select(
            heading=self.addon.getLocalizedString(32034),
            list=options,
            useDetails=True)
        if selection == -1:
            return None

        if selection < len(durations):
            return options[selection]

        dialog = xbmcgui.Dialog()
        date_value = dialog.numeric(
            type=1,
            heading=self.addon.getLocalizedString(32096),
            defaultt=datetime.now().strftime("%d/%m/%Y"))
        if not date_value:
            return None

        time_value = dialog.numeric(
            type=2,
            heading=self.addon.getLocalizedString(32097),
            defaultt=datetime.now().strftime("%H:%M"))
        if not time_value:
            return None

        parts = re.split(r"[./-]", date_value)
        date_format = xbmc.getRegion("dateshortraw").upper()
        date_format = date_format.replace("/", " ").replace(".", " ").replace("-", " ")
        date_tokens = re.findall(r"[DMY]+", date_format)
        parsed = None
        if len(parts) == 3 and len(date_tokens) == 3:
            date_values = {}
            for token, part in zip(date_tokens, parts):
                if token.startswith("D"):
                    date_values["day"] = int(part)
                elif token.startswith("M"):
                    date_values["month"] = int(part)
                elif token.startswith("Y"):
                    date_values["year"] = int(part)
            try:
                hour, minute = (int(value) for value in time_value.split(":"))
                parsed = datetime(
                    year=date_values["year"],
                    month=date_values["month"],
                    day=date_values["day"],
                    hour=hour,
                    minute=minute)
            except (KeyError, TypeError, ValueError):
                parsed = None

        if parsed is None:
            dialog.ok(
                heading=self.addon.getLocalizedString(32001),
                message=self.addon.getLocalizedString(32098))
            return None

        held_until = parsed.replace(
            minute=(parsed.minute // 30) * 30,
            second=0,
            microsecond=0)
        if held_until <= datetime.now():
            dialog.ok(
                heading=self.addon.getLocalizedString(32001),
                message=self.addon.getLocalizedString(32098))
            return None

        item = create_list_item(
            held_until.strftime("%Y-%m-%d %H:%M"),
            "%.1f°C" % status["temp"],
            "timer",
            notification=self.addon.getLocalizedString(32034))
        item.setProperty(
            "command",
            "vacation|%s|%.1f" % (
                held_until.strftime("%Y-%m-%d %H:%M"),
                status["temp"]))
        item.setProperty("until", held_until.strftime("%Y-%m-%d %H:%M"))
        return item

    def mode_menu(self, status):
        xbmc.log(
            "script.eqiva mode menu: status=%r" % status,
            xbmc.LOGINFO)
        options = []
        if status["boost"]:
            options.append(create_list_item(
                self.addon.getLocalizedString(32037), "", "boost_off",
                ["boost", "off"], self.addon.getLocalizedString(32037)))
        else:
            options.append(create_list_item(
                self.addon.getLocalizedString(32038), "", "boost",
                ["boost"], self.addon.getLocalizedString(32039)))

        if not status["auto"] or status["vacation"]:
            options.append(create_list_item(
                self.addon.getLocalizedString(32040), "", "auto",
                ["auto"], self.addon.getLocalizedString(32040)))
        if status["auto"] or status["vacation"]:
            options.append(create_list_item(
                self.addon.getLocalizedString(32041), "", "manual",
                ["manual"], self.addon.getLocalizedString(32041)))

        if status["locked"]:
            options.append(create_list_item(
                self.addon.getLocalizedString(32042), "", "manual",
                ["lock", "off"], self.addon.getLocalizedString(32042)))
        else:
            options.append(create_list_item(
                self.addon.getLocalizedString(32043), "", "manual",
                ["lock", "on"], self.addon.getLocalizedString(32043)))

        selection = xbmcgui.Dialog().select(
            heading=self.addon.getLocalizedString(32044),
            list=options,
            useDetails=True)
        if selection == -1:
            return None
        selected = options[selection]
        xbmc.log(
            "script.eqiva mode selected: label=%s command=%s" % (
                selected.getLabel(),
                selected.getProperty("command")),
            xbmc.LOGINFO)
        return selected

    def device_menu(self, thermostats, status):
        first = status[0]
        mode = self.addon.getLocalizedString(32045) if first["auto"] else \
            self.addon.getLocalizedString(32046)
        if first["vacation"]:
            mode = self.addon.getLocalizedString(32047)
        if first["boost"]:
            mode = self.addon.getLocalizedString(32048)

        temperature_summary = self.addon.getLocalizedString(32049) % first["temp"]
        temperature_summary += " | " + self.addon.getLocalizedString(32050) + ": %i%%" % (
            first["valve"] or 0)
        hold_summary = ""
        if first["vacation"] and first["until"]:
            hold_summary = self.addon.getLocalizedString(32051) + " %s" % first["until"]

        options = [
            create_list_item(self.addon.getLocalizedString(32052), temperature_summary,
                             "temp_%i" % int(first["temp"] * 10),
                             ["SET_TEMPERATURE"], self.addon.getLocalizedString(32052)),
            create_list_item(self.addon.getLocalizedString(32044), mode, "auto",
                             ["SET_MODE"], self.addon.getLocalizedString(32044)),
            create_list_item(self.addon.getLocalizedString(32034), hold_summary, "timer",
                             ["SET_HOLD"], self.addon.getLocalizedString(32034))
        ]
        selection = xbmcgui.Dialog().select(
            heading=" | ".join(item.getLabel() for item in thermostats),
            list=options,
            useDetails=True)
        if selection == -1:
            return None
        return options[selection]

    def execute(self, macs, command, notification, headings=None):
        if headings is None:
            headings = macs
        heading = " | ".join(headings)
        retry = True
        params = command.split("|")
        while retry:
            dialog = xbmcgui.Dialog()
            progress = xbmcgui.DialogProgress()
            progress.create(
                heading=heading,
                message=self._format_progress_message(params))
            try:
                for index, mac in enumerate(macs):
                    progress.update(
                        percent=int(100 * index / len(macs)),
                        message=self._format_progress_message(params))
                    self._exec_eqiva(mac, params, progress)
                    progress.update(
                        percent=int(100 * (index + 1) / len(macs)),
                        message=self._format_progress_message(params))
                dialog.notification(
                    heading,
                    self.addon.getLocalizedString(32059) % notification,
                    get_addon_icon_path())
                return None
            except (Eq3Exception, OSError):
                retry = dialog.yesno(
                    heading=self.addon.getLocalizedString(32001),
                    message=self.addon.getLocalizedString(32060) % notification,
                    autoclose=30000)
            finally:
                progress.close()

    def play(self):
        thermostats = self.select_thermostats()
        if not thermostats:
            return

        macs = [item.getLabel2() for item in thermostats]
        headings = [item.getLabel() for item in thermostats]
        try:
            status = self.synchronize(macs, headings)
        except (Eq3Exception, OSError):
            xbmcgui.Dialog().ok(
                heading=self.addon.getLocalizedString(32001),
                message=self.addon.getLocalizedString(32061))
            return

        selected = self.device_menu(thermostats, status)
        if not selected:
            return

        command = selected.getProperty("command")
        if command == "SET_TEMPERATURE":
            action = self.temperature_menu(status[0])
            if not action:
                return

            command = action.getProperty("command")
            selected_temperature = float(command.split("|")[1])
            notification = "%s %.1f°C" % (
                self.addon.getLocalizedString(32064),
                selected_temperature)
            hold_action = self.hold_menu({"temp": selected_temperature})
            if hold_action:
                hold_command = hold_action.getProperty("command")
                hold_parts = hold_command.split("|")
                if "-" in hold_parts[1]:
                    held_until = datetime.strptime(
                        hold_parts[1],
                        "%Y-%m-%d %H:%M")
                else:
                    hours = int(hold_parts[1])
                    held_until = datetime.now() + timedelta(hours=hours)
                    held_until = held_until - timedelta(minutes=held_until.minute % 30)
                hold_notification = "%s %.1f°C %s %s" % (
                    self.addon.getLocalizedString(32065),
                    selected_temperature,
                    self.addon.getLocalizedString(32051),
                    held_until.strftime("%Y-%m-%d %H:%M"))
                self.execute(macs, hold_command, hold_notification, headings)
            else:
                self.execute(macs, command, notification, headings)
            return

        if command == "SET_MODE":
            action = self.mode_menu(status[0])
        elif command == "SET_HOLD":
            action = self.hold_menu(status[0])
        else:
            action = None

        if action:
            command = action.getProperty("command")
            notification = action.getProperty("notification") or action.getLabel()
            self.execute(macs, command, notification, headings)
