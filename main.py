import math
import random

from kivy.config import Config
Config.set('input', 'mouse', 'mouse,disable_multitouch')

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import (RenderContext, Mesh, ClearColor, ClearBuffers,
                           Callback, Color, Ellipse, Line)
from kivy.graphics.opengl import glEnable, glDisable, GL_DEPTH_TEST
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget

VS = """
$HEADER$
attribute vec3 v_pos;
attribute vec3 v_color;
uniform vec3 cam;
uniform vec2 ang;
uniform vec2 proj;
varying vec3 color;
varying float fog;
void main() {
    vec3 p = v_pos - cam;
    float cy = cos(ang.x);
    float sy = sin(ang.x);
    float cp = cos(ang.y);
    float sp = sin(ang.y);
    float x = p.x * cy - p.z * sy;
    float d = -p.x * sy - p.z * cy;
    float depth = d * cp + p.y * sp;
    float up = -d * sp + p.y * cp;
    float n = 0.1;
    float f = 200.0;
    gl_Position = vec4(x * proj.x, up * proj.y,
                       (f + n) / (f - n) * depth - 2.0 * f * n / (f - n),
                       depth);
    color = v_color;
    fog = clamp(depth / 110.0, 0.0, 1.0);
}
"""

FS = """
$HEADER$
varying vec3 color;
varying float fog;
void main() {
    vec3 sky = vec3(0.55, 0.75, 0.95);
    gl_FragColor = vec4(mix(color, sky, fog * fog), 1.0);
}
"""

FMT = [(b'v_pos', 3, 'float'), (b'v_color', 3, 'float')]
WORLD = 60.0
EYE = 1.7
LIGHT = (0.4, 0.8, 0.3)
_l = math.sqrt(sum(c * c for c in LIGHT))
LIGHT = tuple(c / _l for c in LIGHT)


def height(x, z):
    return (3.0 * math.sin(x * 0.07) * math.cos(z * 0.06)
            + 1.5 * math.sin(x * 0.17 + z * 0.11)
            + 0.8 * math.cos(z * 0.23 - x * 0.05))


class Builder:
    def __init__(self):
        self.v = []

    def tri(self, a, b, c, col, up=False):
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / ln, ny / ln, nz / ln
        if up and ny < 0:
            nx, ny, nz = -nx, -ny, -nz
        dot = nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]
        k = 0.5 + 0.5 * (max(0.0, dot) if up else abs(dot))
        for p in (a, b, c):
            self.v.extend((p[0], p[1], p[2],
                           col[0] * k, col[1] * k, col[2] * k))

    def quad(self, a, b, c, d, col):
        self.tri(a, b, c, col)
        self.tri(a, c, d, col)

    def terrain(self, rng):
        n = 50
        step = 2 * WORLD / n
        for i in range(n):
            for j in range(n):
                x0, z0 = -WORLD + i * step, -WORLD + j * step
                x1, z1 = x0 + step, z0 + step
                p00 = (x0, height(x0, z0), z0)
                p10 = (x1, height(x1, z0), z0)
                p01 = (x0, height(x0, z1), z1)
                p11 = (x1, height(x1, z1), z1)
                avg = (p00[1] + p10[1] + p01[1] + p11[1]) / 4.0
                t = max(0.0, min(1.0, (avg + 4.0) / 8.0))
                g = 0.30 + 0.35 * t + rng.uniform(-0.04, 0.04)
                col = (0.18 + 0.30 * t * t, g, 0.12 + 0.05 * t)
                self.tri(p00, p01, p10, col, up=True)
                self.tri(p10, p01, p11, col, up=True)

    def tree(self, x, z, s):
        y0 = height(x, z) - 0.1
        r = 0.25 * s
        h = 1.6 * s
        bark = (0.40, 0.26, 0.14)
        pts = [(x - r, z - r), (x + r, z - r), (x + r, z + r), (x - r, z + r)]
        for k in range(4):
            ax, az = pts[k]
            bx, bz = pts[(k + 1) % 4]
            self.quad((ax, y0, az), (bx, y0, bz),
                      (bx, y0 + h, bz), (ax, y0 + h, az), bark)
        self.cone(x, z, y0 + h * 0.7, 1.5 * s, 2.8 * s, (0.10, 0.38, 0.14))
        self.cone(x, z, y0 + h * 0.7 + 1.6 * s, 1.1 * s, 2.4 * s,
                  (0.14, 0.46, 0.18))

    def cone(self, x, z, y, radius, h, col, seg=8):
        apex = (x, y + h, z)
        for k in range(seg):
            a0 = 2 * math.pi * k / seg
            a1 = 2 * math.pi * (k + 1) / seg
            b0 = (x + radius * math.cos(a0), y, z + radius * math.sin(a0))
            b1 = (x + radius * math.cos(a1), y, z + radius * math.sin(a1))
            self.tri(b0, b1, apex, col)


class Hud(Widget):
    def __init__(self, world, **kw):
        super().__init__(**kw)
        self.world = world
        Clock.schedule_interval(self.redraw, 1 / 30.0)

    def redraw(self, dt):
        w = self.world
        self.canvas.clear()
        with self.canvas:
            Color(1, 1, 1, 0.9)
            cx, cy = Window.width / 2.0, Window.height / 2.0
            Line(points=[cx - 8, cy, cx + 8, cy], width=1.2)
            Line(points=[cx, cy - 8, cx, cy + 8], width=1.2)
            if w.stick_id is not None:
                ox, oy = w.stick_origin
                kx, ky = w.stick_pos
                Color(1, 1, 1, 0.25)
                Ellipse(pos=(ox - 70, oy - 70), size=(140, 140))
                Color(1, 1, 1, 0.5)
                Ellipse(pos=(kx - 30, ky - 30), size=(60, 60))


class World(Widget):
    def __init__(self, **kw):
        self.canvas = RenderContext(compute_normal_mat=False)
        self.canvas.shader.vs = VS
        self.canvas.shader.fs = FS
        super().__init__(**kw)
        rng = random.Random(42)
        b = Builder()
        b.terrain(rng)
        self.trees = []
        while len(self.trees) < 140:
            x = rng.uniform(-WORLD + 3, WORLD - 3)
            z = rng.uniform(-WORLD + 3, WORLD - 3)
            if math.hypot(x, z) < 6:
                continue
            s = rng.uniform(0.8, 1.5)
            self.trees.append((x, z, 0.5 * s))
            b.tree(x, z, s)
        with self.canvas:
            ClearColor(0.55, 0.75, 0.95, 1)
            ClearBuffers(clear_color=True, clear_depth=True)
            Callback(lambda inst: glEnable(GL_DEPTH_TEST))
            data = b.v
            chunk = 60000 * 6
            for i in range(0, len(data), chunk):
                part = data[i:i + chunk]
                Mesh(vertices=part, indices=list(range(len(part) // 6)),
                     fmt=FMT, mode='triangles')
            Callback(lambda inst: glDisable(GL_DEPTH_TEST))
        self.px, self.pz = 0.0, 0.0
        self.yaw, self.pitch = 0.0, 0.0
        self.stick_id = None
        self.stick_origin = (0, 0)
        self.stick_pos = (0, 0)
        self.look_id = None
        self.keys = set()
        Window.bind(on_key_down=self.key_down, on_key_up=self.key_up)
        self.bind(size=self.on_resize)
        Clock.schedule_interval(self.update, 1 / 60.0)

    def on_resize(self, *a):
        fy = 1.0 / math.tan(math.radians(35))
        fx = fy * self.height / max(1.0, self.width)
        self.canvas['proj'] = (fx, fy)

    def key_down(self, win, key, scancode, codepoint, mods):
        if codepoint:
            self.keys.add(codepoint.lower())

    def key_up(self, win, key, scancode, *a):
        self.keys.clear()

    def on_touch_down(self, touch):
        if touch.x < self.width * 0.4 and self.stick_id is None:
            self.stick_id = touch.uid
            self.stick_origin = (touch.x, touch.y)
            self.stick_pos = (touch.x, touch.y)
        elif touch.x >= self.width * 0.4 and self.look_id is None:
            self.look_id = touch.uid
        return True

    def on_touch_move(self, touch):
        if touch.uid == self.stick_id:
            ox, oy = self.stick_origin
            dx, dy = touch.x - ox, touch.y - oy
            d = math.hypot(dx, dy)
            if d > 70:
                dx, dy = dx * 70 / d, dy * 70 / d
            self.stick_pos = (ox + dx, oy + dy)
        elif touch.uid == self.look_id:
            self.yaw -= touch.dx * 0.006
            self.pitch = max(-1.4, min(1.4, self.pitch + touch.dy * 0.006))
        return True

    def on_touch_up(self, touch):
        if touch.uid == self.stick_id:
            self.stick_id = None
        if touch.uid == self.look_id:
            self.look_id = None
        return True

    def update(self, dt):
        dt = min(dt, 0.05)
        ix = iz = 0.0
        if self.stick_id is not None:
            ox, oy = self.stick_origin
            kx, ky = self.stick_pos
            ix, iz = (kx - ox) / 70.0, (ky - oy) / 70.0
        if 'w' in self.keys: iz += 1
        if 's' in self.keys: iz -= 1
        if 'd' in self.keys: ix += 1
        if 'a' in self.keys: ix -= 1
        sy, cy = math.sin(self.yaw), math.cos(self.yaw)
        mx = -sy * iz + cy * ix
        mz = -cy * iz - sy * ix
        speed = 7.0
        self.px += mx * speed * dt
        self.pz += mz * speed * dt
        lim = WORLD - 1.0
        self.px = max(-lim, min(lim, self.px))
        self.pz = max(-lim, min(lim, self.pz))
        for tx, tz, tr in self.trees:
            dx, dz = self.px - tx, self.pz - tz
            d = math.hypot(dx, dz)
            if d < tr + 0.4:
                if d < 1e-4:
                    dx, dz, d = 1.0, 0.0, 1.0
                push = tr + 0.4
                self.px = tx + dx / d * push
                self.pz = tz + dz / d * push
        y = height(self.px, self.pz) + EYE
        self.canvas['cam'] = (self.px, y, self.pz)
        self.canvas['ang'] = (self.yaw, self.pitch)


class Game3DApp(App):
    def build(self):
        root = FloatLayout()
        world = World()
        root.add_widget(world)
        root.add_widget(Hud(world))
        return root


if __name__ == "__main__":
    Game3DApp().run()
