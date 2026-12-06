from logic import ShapeI, ShapeO, ShapeT, ShapeL, ShapeDot
import random

# Fix #8: distinct grey shade per shape type for readability
SHAPE_COLORS = {
    ShapeI:    (240, 240, 240),  # near-white
    ShapeT:    (200, 200, 200),  # light grey
    ShapeL:    (160, 160, 160),  # mid grey
    ShapeO:    (125, 125, 125),  # grey
    ShapeDot:  (95,  95,  95 ),  # dark grey
}


class ShapeFactory:
    @staticmethod
    def get_random_shape():
        shape_class = random.choice(list(SHAPE_COLORS))
        return shape_class(3, 0, SHAPE_COLORS[shape_class])