# Copyright 2025 The tcs34725_color Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""TCS34725 RGB color sensor driver (I2C)."""

import random
import time


class FakeTCS34725Driver:
    """Fake driver generating random color data without hardware."""

    def __init__(self, **kwargs):
        """Initialize fake driver (no hardware needed)."""
        self._r = 0.6
        self._g = 0.4
        self._b = 0.3

    def read_rgbc(self):
        """Return (red, green, blue, clear) as normalised 0.0-1.0 floats."""
        self._r = max(0.0, min(1.0, self._r + random.gauss(0.0, 0.02)))
        self._g = max(0.0, min(1.0, self._g + random.gauss(0.0, 0.02)))
        self._b = max(0.0, min(1.0, self._b + random.gauss(0.0, 0.02)))
        clear = (self._r + self._g + self._b) / 3.0
        return self._r, self._g, self._b, clear

    def read_lux(self):
        """Return approximate illuminance in lux."""
        return 250.0 + random.gauss(0.0, 10.0)

    def close(self):
        """Release resources (no-op for fake driver)."""


class TCS34725Driver:
    """I2C driver for TCS34725 RGB color sensor."""

    # Command bit (must be set) + auto-increment
    CMD = 0x80
    CMD_AI = 0xA0  # CMD | auto-increment

    # Registers
    REG_ENABLE = 0x00
    REG_ATIME = 0x01
    REG_CONTROL = 0x0F
    REG_ID = 0x12
    REG_STATUS = 0x13
    REG_CDATAL = 0x14
    REG_RDATAL = 0x16
    REG_GDATAL = 0x18
    REG_BDATAL = 0x1A

    # Enable bits
    ENABLE_PON = 0x01   # Power ON
    ENABLE_AEN = 0x02   # ADC enable

    # Gain values
    _GAIN_MAP = {
        '1x': (0x00, 1),
        '4x': (0x01, 4),
        '16x': (0x02, 16),
        '60x': (0x03, 60),
    }

    # Integration time presets (ms)
    _INTEG_MAP = {
        '2.4ms': (0xFF, 2.4),
        '24ms': (0xF6, 24.0),
        '50ms': (0xEB, 50.0),
        '101ms': (0xD5, 101.0),
        '154ms': (0xC0, 154.0),
        '700ms': (0x00, 700.0),
    }

    def __init__(self, bus: int = 1, address: int = 0x29,
                 integration: str = '101ms', gain: str = '4x'):
        """Initialize TCS34725 driver on given I2C bus."""
        from smbus2 import SMBus

        self.address = address
        self.bus = SMBus(bus)

        if integration not in self._INTEG_MAP:
            raise ValueError(
                f'Invalid integration: {integration}. '
                f'Choose from {list(self._INTEG_MAP)}')
        if gain not in self._GAIN_MAP:
            raise ValueError(
                f'Invalid gain: {gain}. '
                f'Choose from {list(self._GAIN_MAP)}')

        atime_reg, self._integ_ms = self._INTEG_MAP[integration]
        gain_reg, self._gain_val = self._GAIN_MAP[gain]

        # Max count for current integration time
        self._max_count = min(65535, int(256 - atime_reg) * 1024)
        if self._max_count == 0:
            self._max_count = 65535

        # Power ON
        self.bus.write_byte_data(
            self.address, self.CMD | self.REG_ENABLE, self.ENABLE_PON)
        time.sleep(0.003)

        # Set integration time and gain
        self.bus.write_byte_data(
            self.address, self.CMD | self.REG_ATIME, atime_reg)
        self.bus.write_byte_data(
            self.address, self.CMD | self.REG_CONTROL, gain_reg)

        # Enable ADC
        self.bus.write_byte_data(
            self.address, self.CMD | self.REG_ENABLE,
            self.ENABLE_PON | self.ENABLE_AEN)

        # Wait for first integration cycle
        time.sleep(self._integ_ms / 1000.0 + 0.010)

    def _read_word(self, reg):
        """Read 16-bit little-endian value from register pair."""
        data = self.bus.read_i2c_block_data(
            self.address, self.CMD_AI | reg, 2)
        return data[1] << 8 | data[0]

    def read_rgbc(self):
        """Return (red, green, blue, clear) normalised to 0.0-1.0."""
        clear = self._read_word(self.REG_CDATAL)
        red = self._read_word(self.REG_RDATAL)
        green = self._read_word(self.REG_GDATAL)
        blue = self._read_word(self.REG_BDATAL)

        if clear == 0:
            return 0.0, 0.0, 0.0, 0.0

        # Normalise RGB against clear channel
        r = min(1.0, red / clear)
        g = min(1.0, green / clear)
        b = min(1.0, blue / clear)
        c = min(1.0, clear / self._max_count)

        return r, g, b, c

    def read_lux(self):
        """Return approximate illuminance in lux (DN40 formula)."""
        red = self._read_word(self.REG_RDATAL)
        green = self._read_word(self.REG_GDATAL)
        blue = self._read_word(self.REG_BDATAL)

        # DN40 application note: lux = (-0.32466*R + 1.57837*G + -0.73191*B)
        # Adjusted for gain and integration time
        lux_raw = -0.32466 * red + 1.57837 * green + -0.73191 * blue

        # CPL = (ATIME_ms * GAIN) / (GA * DF)
        # GA = glass attenuation factor (1.0 for open air)
        # DF = device factor (310 for TCS34725)
        cpl = (self._integ_ms * self._gain_val) / 310.0

        if cpl == 0.0:
            return 0.0

        lux = lux_raw / cpl
        return max(0.0, lux)

    def close(self):
        """Power off the sensor and release the I2C bus."""
        try:
            self.bus.write_byte_data(
                self.address, self.CMD | self.REG_ENABLE, 0x00)
        except OSError:
            pass
        self.bus.close()
