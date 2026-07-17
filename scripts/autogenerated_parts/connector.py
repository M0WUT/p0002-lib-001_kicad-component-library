from dataclasses import dataclass, field
from enum import Enum, auto, StrEnum
from pathlib import Path
from typing import Optional, Generator


class PinNumbering(Enum):
    ODD_EVEN = auto()
    SEQUENTIAL = auto()
    IC = auto()


class ConnectorType(Enum):
    HEADER = auto()
    SOCKET = auto()


class FillType(StrEnum):
    NONE = "none"
    OUTLINE = "outline"
    BACKGROUND = "background"


def mils_to_mm(x: float) -> float:
    return inch_to_mm(x / 1000)


def inch_to_mm(x: float) -> float:
    return 25.4 * x


class Shape:
    stroke_mm: float
    fill_type: FillType

    def __str__(self) -> str:
        return f"""\t\t\t\t(stroke
\t\t\t\t\t(width {self.stroke_mm})
\t\t\t\t\t(type default)
\t\t\t\t)
\t\t\t\t(fill
\t\t\t\t\t(type {self.fill_type})
\t\t\t\t)
\t\t\t)\n"""


@dataclass
class Line(Shape):
    pts: list[tuple[float, float]]
    stroke_mm: float = 0
    fill_type: FillType = FillType.NONE

    def __str__(self) -> str:

        pts_str = " ".join([f"(xy {x} {y})" for (x, y) in self.pts])

        return f"""\t\t\t(polyline
\t\t\t\t(pts
\t\t\t\t\t{pts_str}
\t\t\t\t)\n""" + super().__str__()


@dataclass
class Rectangle(Shape):
    centre_x_mm: float
    centre_y_mm: float
    width_mm: float
    height_mm: float
    stroke_mm: float = 0
    fill_type: FillType = FillType.BACKGROUND

    def __str__(self) -> str:
        return (
            f"""\t\t\t(rectangle
\t\t\t\t(start {round(self.centre_x_mm - 0.5*self.width_mm,3)} {round(self.centre_y_mm - 0.5 * self.height_mm,3)})
\t\t\t\t(end {round(self.centre_x_mm + 0.5*self.width_mm,3)} {round(self.centre_y_mm + 0.5 * self.height_mm,3)})\n"""
            + super().__str__()
        )


@dataclass
class Circle(Shape):
    centre_x_mm: float
    centre_y_mm: float
    radius_mm: float
    stroke_mm: float = 0
    fill_type: FillType = FillType.NONE

    def __str__(self) -> str:
        return f"""\t\t\t(circle
\t\t\t\t(center {self.centre_x_mm} {self.centre_y_mm})
\t\t\t\t(radius {self.radius_mm})\n""" + super().__str__()


@dataclass
class Pin:
    x_pos_mm: float
    y_pos_mm: float
    rotation_deg: float
    name: str
    number: int | str
    pin_length_mm: float = inch_to_mm(0.15)
    electrical_type: str = "passive"
    graphic_offset: float = 0

    def __post_init__(self):
        self.offset_sign = -1 if self.rotation_deg == 180 else 1

    def __str__(self) -> str:
        return f"""\t\t\t(pin {self.electrical_type} line (at {self.x_pos_mm} {self.y_pos_mm} {self.rotation_deg}) (length {self.pin_length_mm})
\t\t\t\t(name "{self.name}" (effects (font (size 1.27 1.27))))
\t\t\t\t(number "{self.number}" (effects (font (size 1.27 1.27))))
\t\t\t)\n"""


class ConnectorPin(Pin):
    def __str__(self) -> str:
        pin_end_x = self.x_pos_mm + self.offset_sign * self.pin_length_mm

        return super().__str__() + str(
            Line(
                pts=[
                    (pin_end_x, self.y_pos_mm),
                    (
                        -1
                        * self.offset_sign
                        * abs(self.graphic_offset + mils_to_mm(25)),
                        self.y_pos_mm,
                    ),
                ]
            )
        )


class HeaderPin(ConnectorPin):
    def __str__(self) -> str:
        return super().__str__() + str(
            Rectangle(
                centre_x_mm=-1 * self.offset_sign * self.graphic_offset,
                centre_y_mm=self.y_pos_mm,
                width_mm=1.016,
                height_mm=0.254,
                stroke_mm=0.381,
                fill_type=FillType.NONE,
            )
        )


class SocketPin(ConnectorPin):
    def __str__(self) -> str:
        return super().__str__() + str(
            Circle(
                centre_x_mm=-1 * self.offset_sign * self.graphic_offset,
                centre_y_mm=self.y_pos_mm,
                radius_mm=mils_to_mm(25),
            )
        )


@dataclass
class SymbolProperty:
    name: str
    value: str
    x_pos_mm: float = 0
    y_pos_mm: float = 0
    rotation_deg: float = 0
    show_name: bool = False
    do_not_autoplace: bool = False
    hide: bool = True

    def __str__(self) -> str:
        return f"""		(property "{self.name}" "{self.value}"
\t\t\t(at {self.x_pos_mm} {self.y_pos_mm} {self.rotation_deg})
\t\t\t(show_name {'yes' if self.show_name else 'no'})
\t\t\t(do_not_autoplace {'yes' if self.do_not_autoplace else 'no'})
\t\t\t{'(hide yes)' if self.hide else ''}
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t)
\t\t)\n"""


@dataclass
class ConnectorSymbol:
    name: str
    manufacturer: str
    mpn: str
    footprint: str
    datasheet: str
    pins_per_column: int
    connector_type: ConnectorType
    num_columns: int = 1
    pin_numbering: PinNumbering = PinNumbering.ODD_EVEN
    num_mounting_pins: int = 0
    num_shield_pins: int = 0
    description: str = ""
    jlcpcb_order_num: str = ""
    refdes: str = "CN"
    symbol_pin_pitch_mm = 2.54
    hide_pin_names: bool = False
    hide_pin_numbers: bool = False

    def __post_init__(self):
        self.pins: list[Pin] = []
        self.properties: list[SymbolProperty] = []
        self.shapes: list[Shape] = []

        self.total_aux_pins = self.num_mounting_pins + self.num_shield_pins
        if self.num_mounting_pins and self.num_shield_pins:
            # Add gap for space
            self.total_aux_pins += 1

        self.generate_properties()
        self.generate_pins()

    def generate_pins(self) -> None:
        pin_cls = (
            HeaderPin if self.connector_type == ConnectorType.HEADER else SocketPin
        )

        if self.total_aux_pins == 0:
            pin_x_pos_mm = 0
            minimum_symbol_width = 0
        else:
            pin_x_pos_mm = inch_to_mm(0.1) * (3 + self.total_aux_pins // 2)
            minimum_symbol_width = inch_to_mm(0.1) * 2 * (1 + self.total_aux_pins // 2)

        if self.num_columns == 1:
            pin_x_pos_mm = max(pin_x_pos_mm, 5.08)
            for x in range(self.pins_per_column):
                self.add_pin(
                    pin_cls(
                        -pin_x_pos_mm,
                        -1 * self.symbol_pin_pitch_mm * x,
                        0,
                        "",
                        x + 1,
                        graphic_offset=0 if self.num_columns == 1 else mils_to_mm(50),
                    )
                )
                minimum_symbol_width = max(minimum_symbol_width, 2.54)
        else:
            # Dual row header
            pin_x_pos_mm = max(pin_x_pos_mm, 7.62)
            minimum_symbol_width = max(minimum_symbol_width, 5.08)
            for x in range(self.pins_per_column):

                if self.pin_numbering == PinNumbering.ODD_EVEN:
                    # 1 | 2
                    # 3 | 4
                    # 5 | 6
                    # N-1 | N
                    left_pin_number = 2 * x + 1
                    right_pin_number = 2 * x + 2
                elif self.pin_numbering == PinNumbering.SEQUENTIAL:
                    # 1 | N/2
                    # 2 | N/2 + 1
                    # 3 | N/2 + 3
                    # N/2-1 | N
                    left_pin_number = x + 1
                    right_pin_number = x + 1 + self.pins_per_column
                elif self.pin_numbering == PinNumbering.IC:
                    # 1 | N
                    # 2 | N-1
                    # 3 | N-2
                    left_pin_number = x + 1
                    right_pin_number = 2 * self.pins_per_column - x

                self.add_pin(
                    pin_cls(
                        -pin_x_pos_mm,
                        -1 * self.symbol_pin_pitch_mm * x,
                        0,
                        "",
                        left_pin_number,
                        pin_length_mm=5.08,
                        graphic_offset=0 if self.num_columns == 1 else mils_to_mm(50),
                    )
                )

                self.add_pin(
                    pin_cls(
                        pin_x_pos_mm,
                        -1 * self.symbol_pin_pitch_mm * x,
                        180,
                        "",
                        right_pin_number,
                        pin_length_mm=5.08,
                        graphic_offset=0 if self.num_columns == 1 else mils_to_mm(50),
                    )
                )

        # Add mounting pins
        aux_pin_y_mm = -1 * (self.pins_per_column - 1) * self.symbol_pin_pitch_mm

        if self.num_shield_pins:
            aux_pin_y_mm -= inch_to_mm(0.5)
        elif self.num_mounting_pins:
            aux_pin_y_mm -= inch_to_mm(0.4)

        aux_pins_start_x_mm = -1 * inch_to_mm(0.1) * ((self.total_aux_pins - 1) // 2)
        for x in range(self.num_mounting_pins):
            self.add_pin(
                Pin(
                    aux_pins_start_x_mm + x * inch_to_mm(0.1),
                    aux_pin_y_mm,
                    90,
                    "MNT",
                    f"MP{x+1}",
                    inch_to_mm(0.15),
                )
            )

        # Add shield pins
        for x in range(self.num_shield_pins):
            self.add_pin(
                Pin(
                    aux_pins_start_x_mm
                    + (
                        x
                        + self.num_mounting_pins
                        + (1 if self.num_mounting_pins and self.num_shield_pins else 0)
                    )
                    * inch_to_mm(0.1),
                    aux_pin_y_mm,
                    90,
                    "SHIELD",
                    f"SH{x+1}",
                    inch_to_mm(0.15),
                )
            )

        rectangle_height_mm = self.symbol_pin_pitch_mm * self.pins_per_column
        if self.num_shield_pins:
            rectangle_height_mm += inch_to_mm(0.3)
        elif self.num_mounting_pins:
            rectangle_height_mm += inch_to_mm(0.2)
        self.shapes.append(
            Rectangle(
                0,
                -1 * (0.5 * rectangle_height_mm - mils_to_mm(50)),
                minimum_symbol_width,
                rectangle_height_mm,
            )
        )

    def calculate_refdes_position(self) -> tuple[float, float]:
        if self.total_aux_pins == 0:
            return 0, 2.54
        else:
            return 0, 5.08

    def calculate_value_position(self) -> tuple[float, float]:
        if self.total_aux_pins == 0:
            return 0, -self.symbol_pin_pitch_mm * self.pins_per_column
        else:
            return 0, 2.54

    def generate_properties(self) -> None:
        x, y = self.calculate_refdes_position()
        self.add_property(
            SymbolProperty(
                "Reference",
                self.refdes,
                hide=False,
                x_pos_mm=x,
                y_pos_mm=y,
                do_not_autoplace=True,
            )
        )
        x, y = self.calculate_value_position()
        self.add_property(
            SymbolProperty(
                "Value",
                self.mpn,
                hide=False,
                x_pos_mm=x,
                y_pos_mm=y,
                do_not_autoplace=True,
            )
        )
        MISC_PROPERTIES = {
            "Footprint": self.footprint,
            "Datasheet": self.datasheet,
            "Description": self.description,
            "Manufacturer": self.manufacturer,
            "MPN": self.mpn,
            "JLCPCB Order #": self.jlcpcb_order_num,
        }
        for name, value in MISC_PROPERTIES.items():
            self.add_property(SymbolProperty(name, value))

    def add_pin(self, pin: Pin) -> None:
        self.pins.append(pin)

    def add_property(self, property: SymbolProperty) -> None:
        self.properties.append(property)

    def generate_pin_properties(self) -> str:
        result = ""
        if self.hide_pin_names:
            result += "\t\t(pin_names\n\t\t\t(hide yes)\n\t\t)"
        if self.hide_pin_numbers:
            result += "\t\t(pin_names\n\t\t\t(hide yes)\n\t\t)"
        if result:
            result = "\n" + result
        return result

    def __str__(self) -> str:
        symbol_name = f"{self.manufacturer}_{self.mpn}"
        return (
            f"""\t(symbol "{symbol_name}"
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(in_pos_files yes){self.generate_pin_properties()}
		(duplicate_pin_numbers_are_jumpers no)\n"""
            + "".join([str(x) for x in self.properties])
            + f'\t\t(symbol "{symbol_name}_1_1"\n'
            + "".join([str(x) for x in self.pins])
            + "".join(str(x) for x in self.shapes)
            + "\t\t)"
            + "\n\t\t(embedded_fonts no)"
            + "\n\t)"
        )


@dataclass
class ConnectorLibrary:
    output_path: Path

    def __post_init__(self):
        self.symbols: list[ConnectorSymbol] = []

    def add_symbol(self, symbol: ConnectorSymbol) -> None:
        self.symbols.append(symbol)

    def write_file(self) -> None:

        with open(self.output_path, "w+") as file:
            file.write("""(kicad_symbol_lib
	(version 20251024)
	(generator "m0wut")
	(generator_version "10.0")\n""")
            file.write("".join([str(x) for x in self.symbols]))
            file.write("\n)")


def test_library():
    lib = ConnectorLibrary(
        Path(
            "C:/Users/Dan/Documents/Projects/P0002_KicadWorkflow/libraries/P0002-LIB-001_KicadComponentLibrary/Test_WUT.kicad_sym"
        )
    )
    lib.add_symbol(
        ConnectorSymbol(
            "Test",
            "Conn",
            "02x04_HEader_IC_No_mounting",
            "test",
            "test_sheet",
            4,
            ConnectorType.HEADER,
            num_columns=2,
            pin_numbering=PinNumbering.IC,
            num_mounting_pins=0,
        )
    )

    lib.add_symbol(
        ConnectorSymbol(
            "Test",
            "Conn",
            "02x04_Socket_IC_No_mounting",
            "test",
            "test_sheet",
            4,
            ConnectorType.SOCKET,
            num_columns=2,
            pin_numbering=PinNumbering.IC,
            num_mounting_pins=0,
        )
    )

    lib.add_symbol(
        ConnectorSymbol(
            "Test",
            "Conn",
            "01x04_HEader_No_mounting",
            "test",
            "test_sheet",
            4,
            ConnectorType.HEADER,
            num_columns=1,
            pin_numbering=PinNumbering.IC,
            num_mounting_pins=0,
        )
    )

    lib.add_symbol(
        ConnectorSymbol(
            "Test",
            "Conn",
            "01x04_Socket_No_mounting",
            "test",
            "test_sheet",
            4,
            ConnectorType.SOCKET,
            num_columns=1,
            pin_numbering=PinNumbering.IC,
            num_mounting_pins=0,
        )
    )
    import random

    for x in range(5):
        lib.add_symbol(
            ConnectorSymbol(
                "Test",
                "Conn",
                f"Random test {x}",
                "test",
                "test_sheet",
                4,
                ConnectorType.SOCKET,
                num_columns=1,
                pin_numbering=PinNumbering.IC,
                num_mounting_pins=random.randint(0, 5),
                num_shield_pins=random.randint(0, 5),
            )
        )

    lib.write_file()


def add_connectors(library_dir: Path, worksheet_values: Generator):
    standard_lib = ConnectorLibrary(library_dir / "connector_auto_wut.kicad_sym")
    preferred_lib = ConnectorLibrary(library_dir / "aaa_connector_auto_wut.kicad_sym")

    for (
        manufacturer,
        mpn,
        preferred,
        footprint,
        height,
        datasheet,
        jlcpcb_order_num,
        pins_per_row,
        num_rows,
        pin_numbering,
        pitch_mm,
        connector_type,
        num_mounting_pins,
        num_shield_pins,
    ) in worksheet_values:

        if manufacturer == "Manufacturer":
            continue

        pins_per_row = int(pins_per_row)
        num_rows = int(num_rows)
        num_mounting_pins = int(num_mounting_pins)
        num_shield_pins = int(num_shield_pins)

        # Connector Type
        connector_type_dict = {
            "Header": ConnectorType.HEADER,
            "Socket": ConnectorType.SOCKET,
        }
        try:
            connector_type = connector_type_dict[connector_type]
        except KeyError:
            raise ValueError(
                f"Unsupported connector type: {connector_type}. Allowed values: {connector_type_dict.keys()}"
            )

        # Pin numbering
        pin_numbering_dict = {
            "Odd_Even": PinNumbering.ODD_EVEN,
            "Sequential": PinNumbering.SEQUENTIAL,
            "IC": PinNumbering.IC,
        }

        try:
            pin_numbering = pin_numbering_dict[pin_numbering]
        except KeyError:
            if num_rows > 1:
                # Only care if multi row header
                raise ValueError(
                    f"Unsupported pin numbering scheme: {pin_numbering}. Allowed values: {pin_numbering_dict.keys()}"
                )

        lib = preferred_lib if preferred == "Y" else standard_lib

        description = f"{pitch_mm}mm pitch {num_rows}x{pins_per_row} {'header' if connector_type == ConnectorType.HEADER else 'socket'}"
        lib.add_symbol(
            ConnectorSymbol(
                f"{manufacturer}_{mpn}",
                manufacturer,
                mpn,
                footprint,
                datasheet,
                pins_per_row,
                connector_type,
                num_rows,
                pin_numbering,
                num_mounting_pins,
                num_shield_pins,
                description=description,
                jlcpcb_order_num=jlcpcb_order_num,
            )
        )
    standard_lib.write_file()
    preferred_lib.write_file()


if __name__ == "__main__":
    test_library()
