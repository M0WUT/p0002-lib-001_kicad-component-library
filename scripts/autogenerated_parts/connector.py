from dataclasses import dataclass, field
from enum import Enum, auto, StrEnum
from pathlib import Path
from typing import Optional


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
    number: int
    pin_length_mm: float = 3.81
    electrical_type: str = "passive"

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
                    (pin_end_x + self.offset_sign * 0.635, self.y_pos_mm),
                ]
            )
        )


class HeaderPin(ConnectorPin):
    def __str__(self) -> str:
        return super().__str__() + str(
            Rectangle(
                centre_x_mm=self.x_pos_mm
                + self.offset_sign * (self.pin_length_mm + 1.27),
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
                centre_x_mm=self.x_pos_mm
                + self.offset_sign * (self.pin_length_mm + 1.27),
                centre_y_mm=self.y_pos_mm,
                radius_mm=0.635,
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
class Symbol:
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
    jlcpcb_order_num: Optional[str] = None
    refdes: str = "CN"
    symbol_pin_pitch_mm = 2.54
    hide_pin_names: bool = False
    hide_pin_numbers: bool = False

    def __post_init__(self):
        self.pins: list[Pin] = []
        self.properties: list[SymbolProperty] = []
        self.shapes: list[Shape] = []
        self.generate_properties()
        self.generate_pins()

    def generate_pins(self) -> None:
        pin_cls = (
            HeaderPin if self.connector_type == ConnectorType.HEADER else SocketPin
        )

        if self.num_columns == 1:
            pin_x_pos_mm = 5.08
            for x in range(self.pins_per_column):
                self.add_pin(
                    pin_cls(
                        -pin_x_pos_mm,
                        -1 * self.symbol_pin_pitch_mm * x,
                        0,
                        f"Pin_{x+1}",
                        x + 1,
                    )
                )
                minimum_symbol_width = 2.54
        else:
            # Dual row header
            pin_x_pos_mm = 7.62
            minimum_symbol_width = 5.08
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
                        f"Pin_{left_pin_number}",
                        left_pin_number,
                        pin_length_mm=5.08,
                    )
                )

                self.add_pin(
                    pin_cls(
                        pin_x_pos_mm,
                        -1 * self.symbol_pin_pitch_mm * x,
                        180,
                        f"Pin_{right_pin_number}",
                        right_pin_number,
                        pin_length_mm=5.08,
                    )
                )

        self.shapes.append(
            Rectangle(
                0,
                -0.5 * self.symbol_pin_pitch_mm * (self.pins_per_column - 1),
                minimum_symbol_width,
                self.symbol_pin_pitch_mm * self.pins_per_column,
            )
        )

    def calculate_refdes_position(self) -> tuple[float, float]:
        return 0, 2.54

    def calculate_value_position(self) -> tuple[float, float]:
        if self.num_mounting_pins == 0:
            return 0, -self.symbol_pin_pitch_mm * self.pins_per_column
        else:
            raise NotImplementedError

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
            "Description": "TODO",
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
        self.symbols: list[Symbol] = []

    def add_symbol(self, symbol: Symbol) -> None:
        self.symbols.append(symbol)

    def write_file(self) -> None:

        with open(self.output_path, "w+") as file:
            file.write("""(kicad_symbol_lib
	(version 20251024)
	(generator "kicad_symbol_editor")
	(generator_version "10.0")\n""")
            file.write("".join([str(x) for x in self.symbols]))
            file.write("\n)")


def main():
    lib = ConnectorLibrary(
        Path(
            "C:/Users/Dan/Documents/Projects/P0002_KicadWorkflow/libraries/P0002-LIB-001_KicadComponentLibrary/Test_WUT.kicad_sym"
        )
    )
    lib.add_symbol(
        Symbol(
            "Test",
            "JST",
            "12345",
            "test",
            "test_sheet",
            4,
            ConnectorType.HEADER,
            hide_pin_names=True,
            num_columns=2,
            pin_numbering=PinNumbering.IC,
        )
    )

    lib.write_file()


if __name__ == "__main__":
    main()
