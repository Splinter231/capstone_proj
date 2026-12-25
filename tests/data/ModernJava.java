package shapes;

import java.util.List;

public sealed interface Shape permits Shape.Circle, Shape.Square {

    double area();

    record Circle(double radius) implements Shape {
        public Circle {
            if (radius < 0) {
                throw new IllegalArgumentException("radius");
            }
        }

        public double area() {
            return Math.PI * radius * radius;
        }
    }

    record Square(double side) implements Shape {
        public double area() {
            return side * side;
        }
    }

    static String describe(Object shape) {
        if (shape instanceof Circle c && c.radius() > 10) {
            return "big circle";
        }
        return switch (shape) {
            case Circle c -> "circle";
            case Square s -> "square";
            default -> "unknown";
        };
    }

    static String help() {
        var text = """
            Shapes:
              circle, square
            """;
        return text.strip();
    }

    static double total(List<Shape> shapes) {
        return shapes.stream().mapToDouble(Shape::area).sum();
    }
}
