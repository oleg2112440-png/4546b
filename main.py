import random
from kivy.app import App
from kivy.uix.widget import Widget
from kivy.graphics import Color, Rectangle, Ellipse


class Field(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        random.seed(7)
        self.rocks = [(random.random(), random.random(), random.randint(20, 55))
                      for _ in range(12)]
        self.bind(size=self.redraw, pos=self.redraw)

    def redraw(self, *a):
        self.canvas.clear()
        w, h = self.size
        horizon = h * 0.55
        with self.canvas:
            Color(0.45, 0.75, 1)
            Rectangle(pos=(0, horizon), size=(w, h - horizon))
            Color(1, 1, 0.7)
            Ellipse(pos=(w * 0.75, h * 0.8), size=(70, 70))
            Color(1, 1, 1)
            for cx, cy in ((0.2, 0.85), (0.5, 0.75), (0.85, 0.65)):
                Ellipse(pos=(w * cx, h * cy), size=(110, 45))
            Color(0.35, 0.65, 0.3)
            Rectangle(pos=(0, 0), size=(w, horizon))
            for rx, ry, r in self.rocks:
                x, y = rx * (w - 2 * r), ry * (horizon - r)
                Color(0.25, 0.25, 0.25, 0.5)
                Ellipse(pos=(x + 4, y - 4), size=(r * 2, r * 1.3))
                Color(0.5, 0.5, 0.52)
                Ellipse(pos=(x, y), size=(r * 2, r * 1.3))
                Color(0.65, 0.65, 0.68)
                Ellipse(pos=(x + r * 0.3, y + r * 0.5), size=(r * 0.8, r * 0.5))


class SkyRocksApp(App):
    def build(self):
        return Field()


if __name__ == "__main__":
    SkyRocksApp().run()
