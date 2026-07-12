# Standard imports
from pathlib import Path

# Third party imports
from KicadModTree import Pad, FootprintType

# Local imports
from connector import SmdPadInfo, generate_connector_footprint, PinArrangement
from config import KICAD_LIBRARY_DIR


def make_jst_sh_vertical():
    pad_info = SmdPadInfo(
        shape=Pad.SHAPE_ROUNDRECT,
        size_mm=[0.6, 1.55],
    )
    mounting_pad_info = SmdPadInfo(
        shape=Pad.SHAPE_ROUNDRECT,
        size_mm=[1.2, 1.8],
    )
    output_dir = KICAD_LIBRARY_DIR / "Connector_JST_WUT.pretty"
    output_dir.mkdir(parents=True, exist_ok=True)
    for num_pins in range(2, 16):
        name = f"BM{num_pins:02}B-SRSS-TB"
        output_path = output_dir / f"{name}.kicad_mod"
        mounting_pad_x_mm = 0.5 * (num_pins - 1) + 1.3
        generate_connector_footprint(
            name=name,
            footprint_type=FootprintType.SMD,
            num_pins=num_pins,
            outline_x_mm=num_pins + 2,
            outline_y_mm=2.9,
            pin_arrangment=PinArrangement.SINGLE_ROW,
            pad_offset_y_mm=1.775,
            pad_info=pad_info,
            pitch_mm=1,
            mounting_pad_info=mounting_pad_info,
            mounting_pad_pos_mm=[
                (-mounting_pad_x_mm, -0.75),
                (mounting_pad_x_mm, -0.75),
            ],
            output_path=output_path,
            model_path=f"${{KICAD10_3DMODEL_DIR}}/Connector_JST.3dshapes/JST_SH_BM{num_pins:02}B-SRSS-TB_1x{num_pins:02}-1MP_P1.00mm_Vertical.step",
            model_pos_mm=[0, -0.45, 0],
        )


if __name__ == "__main__":
    make_jst_sh_vertical()
