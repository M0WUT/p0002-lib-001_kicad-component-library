from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Optional


class PinNumbering(Enum):
    ODD_EVEN = auto()
    SEQUENTIAL = auto()


class ConnectorType(Enum):
    HEADER = auto()
    SOCKET = auto()


@dataclass
class Pin:
    x_pos_mm: float
    y_pos_mm: float
    rotation_deg: float
    name: str
    number: int
    electrical_type: str = "passive"

    def to_str(self) -> str:
        return f"""\t\t\t(pin {self.electrical_type} line (at {self.x_pos_mm} {self.y_pos_mm} {self.rotation_deg}) (length 2.54)
\t\t\t\t(name "{self.name}" (effects (font (size 1.27 1.27))))
\t\t\t\t(number "{self.number}" (effects (font (size 1.27 1.27))))
\t\t\t)\n"""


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

    def to_str(self) -> str:
        return f"""		(property "{self.name}" "{self.value}"
			(at {self.x_pos_mm} {self.y_pos_mm} {self.rotation_deg})
			(show_name {'yes' if self.show_name else 'no'})
			(do_not_autoplace {'yes' if self.do_not_autoplace else 'no'})
			{'(hide yes)' if self.hide else ''}
			(effects
				(font
					(size 1.27 1.27)
				)
			)
		)\n"""


@dataclass
class Symbol:
    name: str
    manufacturer: str
    mpn: str
    footprint: str
    datasheet: str
    pins_per_column: int
    num_rows: int = 1
    pin_numbering: PinNumbering = PinNumbering.ODD_EVEN
    num_mounting_pins: int = 0
    jlcpcb_order_num: Optional[str] = None
    refdes: str = "CN"
    symbol_pin_pitch_mm = 2.54

    def __post_init__(self):
        self.pins: list[Pin] = []
        self.properties: list[SymbolProperty] = []
        self.generate_properties()
        self.generate_pins()

    def generate_pins(self) -> None:
        if self.num_rows != 1:
            raise NotImplementedError

        for x in range(self.pins_per_column):
            self.add_pin(
                Pin(0, -1 * self.symbol_pin_pitch_mm * x, 0, f"Pin_{x+1}", x + 1)
            )

    def generate_properties(self) -> None:
        self.add_property(SymbolProperty("Reference", self.refdes, hide=False))
        self.add_property(SymbolProperty("Value", self.mpn, hide=False))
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

    def to_str(self) -> str:
        symbol_name = f"{self.manufacturer}_{self.mpn}"
        return (
            f"""\t(symbol "{symbol_name}"
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(in_pos_files yes)
		(duplicate_pin_numbers_are_jumpers no)\n"""
            + "".join([x.to_str() for x in self.properties])
            + f'\t\t(symbol "{symbol_name}_1_1"\n'
            + "".join([x.to_str() for x in self.pins])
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
            file.write("".join([x.to_str() for x in self.symbols]))
            file.write("\n)")


def main():
    lib = ConnectorLibrary(
        Path(
            "C:/Users/Dan/Documents/Projects/P0002_KicadWorkflow/libraries/P0002-LIB-001_KicadComponentLibrary/Test_WUT.kicad_sym"
        )
    )
    lib.add_symbol(Symbol("Test", "JST", "12345", "test", "test_sheet", 4))

    lib.write_file()


if __name__ == "__main__":
    main()
