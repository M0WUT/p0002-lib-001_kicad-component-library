# Standard imports
from enum import Enum, auto
from math import floor
from pathlib import Path
from dataclasses import dataclass, field
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union


from KicadModTree import *
from typing import Optional

# Third party imports

# Local imports


class PinArrangement(Enum):
    SINGLE_ROW = auto()


@dataclass(frozen=True)
class PadInfo:
    type: str  # Expect to be from KicadModTree Pad.TYPE_xxx
    shape: str
    size_mm: list[float]
    drill_size_mm: Optional[float]
    layers: list[str]

    def generate_pad(self, pin_number: int, x_pos_mm: float, y_pos_mm: float) -> Pad:
        raise NotImplementedError


class SMDPadInfo(PadInfo):
    def __init__(self, shape: str, size_mm: list[float]):
        super().__init__(Pad.TYPE_SMT, shape, size_mm, None, Pad.LAYERS_SMT)

    def generate_pad(self, pin_number: int, x_pos_mm: float, y_pos_mm: float) -> Pad:
        return Pad(
            number=pin_number,
            type=self.type,
            shape=self.shape,
            at=[x_pos_mm, y_pos_mm],
            size=self.size_mm,
            layers=self.layers,
            round_radius_handler=RoundRadiusHandler(
                radius_ratio=0.25, maximum_radius=0.25
            ),
        )


class THPadInfo(PadInfo):
    def __init__(
        self,
        shape: str,
        size_mm: list[float],
        drill_mm: float,
    ):
        super().__init__(Pad.TYPE_THT, shape, size_mm, drill_mm, Pad.LAYERS_THT)
        if shape != Pad.SHAPE_CIRCLE:
            raise NotImplementedError

    def generate_pad(self, pin_number: int, x_pos_mm: float, y_pos_mm: float) -> Pad:
        return Pad(
            number=pin_number,
            type=self.type,
            shape=Pad.SHAPE_RECT if pin_number == 1 else self.shape,
            at=[x_pos_mm, y_pos_mm],
            size=self.size_mm,
            drill=self.drill_size_mm,
            layers=self.layers,
        )


def add_outline_from_geometry(
    footprint, output_layer="F.SilkS", offset=0.15, line_width=0.12, close_gap=0.25
):
    """
    Generate a single outline around the footprint.

    Geometry used:
        - all pads
        - all F.Fab geometry

    Output:
        - outline drawn on output_layer

    Args:
        footprint:
            KicadModTree.Footprint object

        output_layer:
            Layer to draw the generated outline on
            e.g. "F.SilkS" or "F.CrtYd"

        offset:
            Distance from component edge to line centre

        line_width:
            Output line width

        close_gap:
            Amount used to bridge gaps between pads/features
    """

    shapes = []

    for node in footprint.children:

        name = node.__class__.__name__

        # ---------------------------------------------------------
        # Pads
        # ---------------------------------------------------------
        if name == "Pad":

            x = node.at.x
            y = node.at.y

            sx = node.size.x / 2
            sy = node.size.y / 2

            shapes.append(box(x - sx, y - sy, x + sx, y + sy))

        # ---------------------------------------------------------
        # F.Fab geometry
        # ---------------------------------------------------------
        elif getattr(node, "layer", None) == "F.Fab":

            if name == "Rectangle":

                shapes.append(box(node.left, node.bottom, node.right, node.top))

            elif name == "PolygonLine":

                points = [(p.x, p.y) for p in node.coordinates]

                if len(points) >= 3:
                    shapes.append(Polygon(points))

            elif name == "Circle":

                shapes.append(
                    Point(node.center.x, node.center.y).buffer(
                        node.radius, resolution=16
                    )
                )

    if not shapes:
        raise RuntimeError("No pads or F.Fab geometry found")

    # -------------------------------------------------------------
    # Combine all geometry
    # -------------------------------------------------------------
    component = unary_union(shapes)

    # -------------------------------------------------------------
    # Remove internal gaps while keeping straight edges
    # -------------------------------------------------------------
    if close_gap > 0:

        component = component.buffer(
            close_gap, join_style=2, cap_style=2, mitre_limit=2.0
        )

        component = component.buffer(
            -close_gap, join_style=2, cap_style=2, mitre_limit=2.0
        )

    # -------------------------------------------------------------
    # Apply final offset
    # -------------------------------------------------------------
    outline = component.buffer(offset, join_style=2, cap_style=2, mitre_limit=2.0)

    polygons = [outline] if outline.geom_type == "Polygon" else list(outline.geoms)

    # -------------------------------------------------------------
    # Draw output outline
    # -------------------------------------------------------------
    for polygon in polygons:

        coords = list(polygon.exterior.coords)

        for start, end in zip(coords[:-1], coords[1:]):

            footprint.append(
                Line(
                    start=Vector2D(start[0], start[1]),
                    end=Vector2D(end[0], end[1]),
                    layer=output_layer,
                    width=line_width,
                )
            )


def get_footprint_bounds(footprint):
    """
    Calculate the minimum and maximum X/Y coordinates
    of all geometry in a KicadModTree footprint.

    Includes:
        - Pads
        - Rectangles
        - PolygonLines
        - Circles
        - Lines

    Returns:
        (min_x, min_y, max_x, max_y)
    """

    min_x = float("inf")
    min_y = float("inf")
    max_x = float("-inf")
    max_y = float("-inf")

    def update_bounds(x1, y1, x2, y2):
        nonlocal min_x, min_y, max_x, max_y

        min_x = min(min_x, x1)
        min_y = min(min_y, y1)
        max_x = max(max_x, x2)
        max_y = max(max_y, y2)

    for node in footprint.children:

        name = node.__class__.__name__

        # ---------------------------------------------------------
        # Pads
        # ---------------------------------------------------------
        if name == "Pad":

            x = node.at.x
            y = node.at.y

            sx = node.size.x / 2
            sy = node.size.y / 2

            update_bounds(x - sx, y - sy, x + sx, y + sy)

        # ---------------------------------------------------------
        # Rectangles (any layer)
        # ---------------------------------------------------------
        elif name == "Rectangle":

            update_bounds(node.left, node.bottom, node.right, node.top)

        # ---------------------------------------------------------
        # PolygonLine (any layer)
        # ---------------------------------------------------------
        elif name == "PolygonLine":

            for point in node.coordinates:

                update_bounds(point.x, point.y, point.x, point.y)

        # ---------------------------------------------------------
        # Circles (any layer)
        # ---------------------------------------------------------
        elif name == "Circle":

            update_bounds(
                node.center.x - node.radius,
                node.center.y - node.radius,
                node.center.x + node.radius,
                node.center.y + node.radius,
            )

        # ---------------------------------------------------------
        # Lines (any layer)
        # ---------------------------------------------------------
        elif name == "Line":

            update_bounds(node.start.x, node.start.y, node.start.x, node.start.y)

            update_bounds(node.end.x, node.end.y, node.end.x, node.end.y)

    if min_x == float("inf"):
        raise RuntimeError("No geometry found in footprint")

    return min_x, min_y, max_x, max_y


def generate_connector_footprint(
    name: str,
    footprint_type: str,
    num_pins: int,
    outline_x_mm: float,
    outline_y_mm: float,
    pin_arrangment: PinArrangement,
    pad_info: PadInfo,
    pitch_mm: float,
    pad_offset_x_mm: float = 0,  # Offset of centre of pads relative to centre of footprint
    pad_offset_y_mm: float = 0,  # Offset of centre of pads relative to centre of footprint
    # Magnitude only, Direction will be inferred from pad location
    # i.e. for top left pad, offsets are left and up
    # for bottom right pad, offsets are right and down
    # if None, no mounting pads will be
    mounting_pad_info: PadInfo | None = None,
    # Offset relative to outside pad
    mounting_pad_pos_mm: list[tuple[float, float]] | None = None,
    output_path: Path | None = None,
    model_path: str | None = None,
    model_pos_mm: list[float] = [0, 0, 0],
    model_scale: list[float] = [1, 1, 1],
    model_rotate: list[float] = [0, 0, 0],
):
    if mounting_pad_pos_mm is None:
        mounting_pad_pos_mm = []

    if output_path is None:
        output_path = Path(f"{name}.kicad_mod")

    print(f"Generating {output_path}")

    footprint = Footprint(name, footprint_type)
    if pin_arrangment == PinArrangement.SINGLE_ROW:

        def _generate_pin_location(pin_number: int) -> tuple[float, float]:
            start_x_mm = -0.5 * (num_pins - 1) * pitch_mm + pad_offset_x_mm
            return (start_x_mm + pin_number * pitch_mm, pad_offset_y_mm)

        # Pin 1 marker goes on centre line at x-pos of first pin
        pin_1_marker_pos_mm = (_generate_pin_location(0)[0], 0)

    else:
        raise NotImplementedError

    for x in range(0, num_pins):
        x_pos_mm, y_pos_mm = _generate_pin_location(x)
        footprint.append(pad_info.generate_pad(x + 1, x_pos_mm, y_pos_mm))

    # Mounting pads
    for index, (x_pos_mm, y_pos_mm) in enumerate(mounting_pad_pos_mm):
        footprint.append(
            mounting_pad_info.generate_pad(f"MP{index+1}", x_pos_mm, y_pos_mm)
        )

    # Fab outline
    footprint.append(
        Rectangle(
            start=[-0.5 * outline_x_mm, -0.5 * outline_y_mm],
            end=[0.5 * outline_x_mm, 0.5 * outline_y_mm],
            layer="F.Fab",
            width=0.1,
        )
    )

    silk_offset_mm = 0.15
    silk_width_mm = 0.12
    courtyard_width_mm = 0.1

    add_outline_from_geometry(
        footprint,
        output_layer="F.SilkS",
        offset=silk_offset_mm,
        line_width=silk_width_mm,
        close_gap=0.6 * pitch_mm,
    )

    add_outline_from_geometry(
        footprint,
        output_layer="F.CrtYd",
        offset=silk_offset_mm + 0.5 * (silk_width_mm + courtyard_width_mm),
        line_width=courtyard_width_mm,
        close_gap=0.6 * pitch_mm,
    )

    # Pin 1 marker on fab layer
    footprint.append(
        Circle(
            center=Vector2D(pin_1_marker_pos_mm), radius=0.2, width=0.4, layer="F.Fab"
        )
    )

    # Silkscreen Refdes
    _, min_y_mm, _, max_y_mm = get_footprint_bounds(footprint)
    ref_des_size_mm = 1

    # Target is to place ref des on closest 0.25mm increment that doesn't clash with courtyard
    # (which should be the outer-most thing)
    exact_number_quarter_mm = (min_y_mm - 0.5 * ref_des_size_mm) / 0.25
    ref_des_y_mm = 0.25 * floor(exact_number_quarter_mm)

    footprint.append(
        Property(
            name=Property.REFERENCE,
            text="REF**",
            at=[0, ref_des_y_mm],
            size=[ref_des_size_mm, ref_des_size_mm],
            thickness=0.15,
        )
    )

    footprint.append(
        Text(text="${REFERENCE}", at=[0, 0], size=[1, 1], thickness=0.15, layer="F.Fab")
    )

    # Silkscreen pin 1 marker
    silkscreen_marker_radius_mm = 0.2
    silkscreen_marker_width_mm = 0.4
    silkscreen_y_mm = (
        max_y_mm + silkscreen_marker_radius_mm + 0.5 * silkscreen_marker_width_mm
    )

    silkscreen_x_mm = _generate_pin_location(0)[0]

    footprint.append(
        Circle(
            center=Vector2D(silkscreen_x_mm, silkscreen_y_mm),
            radius=silkscreen_marker_radius_mm,
            width=silkscreen_marker_width_mm,
            layer="F.SilkS",
        )
    )

    # 3D Model
    footprint.append(
        Model(
            filename=model_path, at=model_pos_mm, scale=model_scale, rotate=model_rotate
        )
    )

    # Hide value field
    footprint.append(
        Property(name=Property.VALUE, text=name, at=[0, 0], layer="F.Fab", hide=True)
    )

    KicadFileHandler(footprint).writeFile(output_path)


def main():
    make_jst_sh_vertical()


if __name__ == "__main__":
    main()
