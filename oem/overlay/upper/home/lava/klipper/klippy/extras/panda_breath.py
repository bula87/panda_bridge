import logging
import threading
import json
import asyncio
import websockets

class PandaBreath:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        
        # Config Settings
        self.host = config.get('host', 'pandabreath.local')
        self.real_sensor_name = config.get('real_sensor')
        self.ui_heater_name_full = config.get('ui_heater')
        self.ui_heater_name = self.ui_heater_name_full.replace("heater_generic ", "")
        self.temp_margin = config.getfloat('temp_margin', 2.0)
        
        self.target_temp = 0.0
        self.panda_uri = f"ws://{self.host}/ws" # Adjust /ws if your URI is different
        
        self.gcode = self.printer.lookup_object('gcode')
        self.gcode.register_command("M141", self.cmd_M141)
        self.gcode.register_command("M191", self.cmd_M191)
        
        # Start the sync timer
        self.reactor.register_timer(self._sync_timer, self.reactor.monotonic() + 1.0)

        self._send_to_panda(0)

    def _is_enabled(self):
        try:
            # Look up the output_pin object
            pin_name = "output_pin Panda_Auto_Mode"
            pin_obj = self.printer.lookup_object(pin_name)
            
            # Get the current value (0 or 1)
            # Accessing the 'value' attribute from the pin's status
            return bool(pin_obj.get_status(self.reactor.monotonic())['value'])
        except Exception as e:
            # If the pin doesn't exist yet, default to True so we don't break
            logging.error(f"[PandaBreath] Could not find pin {e}")
            return True

    def _sync_timer(self, eventtime):
        try:
            ui_h = self.printer.lookup_object(self.ui_heater_name_full)
            
            if not self._is_enabled():
                self.gcode.run_script_from_command(                                             
                        f"SET_HEATER_TEMPERATURE HEATER=\"{self.ui_heater_name}\" TARGET=0")
                        
            ui_target = ui_h.get_status(eventtime).get('target', 0.0)
            if abs(ui_target - self.target_temp) > 0.1:
                self.target_temp = ui_target
                self._send_to_panda(ui_target)

        except Exception as e:
            logging.error(f"[PandaBreath] Sync Error: {e}")
        return eventtime + 1.0

    def _send_to_panda(self, temp):
        """Spawns a background thread to handle the Async WebSocket logic"""
        if not self._is_enabled() and temp > 0:
            return

        def _thread_start():
            # Klipper's main thread is sync; we run the async loop in this sub-thread
            asyncio.run(self._async_send(temp))

        t = threading.Thread(target=_thread_start)
        t.daemon = True
        t.start()

    async def _async_send(self, temp):
        logging.info(f"[PandaBreath] Starting Async Send for {temp}C")
        """The actual logic from your working script adapted for the plugin"""
        power_on = True if temp > 0 else False
        payload = {
            "settings": {
                "work_on": power_on, 
                "work_mode": 2, 
                "set_temp": int(temp)
            }
        }
        
        try:
            # Use your explicit connection logic
            ws = await asyncio.wait_for(websockets.connect(self.panda_uri), timeout=5.0)
            try:
                await ws.send(json.dumps(payload))
                logging.info(f"[PandaBreath] [{temp}C] Success: Message sent.")
            finally:
                await ws.close()
        except asyncio.TimeoutError:
            logging.error(f"[PandaBreath] Connection to {self.host} timed out.")
        except Exception as e:
            logging.error(f"[PandaBreath] WebSocket Exception: {e}")

    def cmd_M141(self, gcmd):
        temp = gcmd.get_float('S', 0.0)
        if not self._is_enabled():
            gcmd.respond_info("[PandaBreath] is DISABLED.")
            return
        self.target_temp = temp
        self.gcode.run_script_from_command(
            f"SET_HEATER_TEMPERATURE HEATER=\"{self.ui_heater_name}\" TARGET={temp}")
        self._send_to_panda(temp)

    def cmd_M191(self, gcmd):
        temp = gcmd.get_float('S', 0.0)
        if not self._is_enabled() or temp <= 0:
            return
        self.cmd_M141(gcmd)
        
        lower = temp - self.temp_margin
        gcmd.respond_info(f"[PandaBreath] Waiting for {self.target_temp}C (+/- {self.temp_margin}C)...")
        
        real_s = self.printer.lookup_object(self.real_sensor_name)
        while True:
            cur = real_s.get_status(self.reactor.monotonic())['temperature']
            if cur >= lower or not self._is_enabled() or self.target_temp <= 0:
                gcmd.respond_info(f"[PandaBreath] M191 target temperature reached {cur}C >= {self.target_temp}C (+/- {self.temp_margin}C).")
                break
            self.reactor.pause(self.reactor.monotonic() + 1.0)

def load_config(config):
    return PandaBreath(config)
