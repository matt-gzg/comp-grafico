# game_circular_drop.py
# Dependências: PyOpenGL, numpy, Pillow (opcional)
# Uso: python game_circular_drop.py

from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *
import sys, time, math, random
import numpy as np

# -------- CONFIGURAÇÃO DO JOGO --------
WINDOW_W, WINDOW_H = 900, 700
RINGS = 8                 # >=8 (requisito)
SECTORS = 16              # >=5 (requisito)
OUTER_RADIUS = 8.0
SPAWN_INTERVAL = 700      # ms entre spawns (ajustável pela dificuldade)
ITEM_SPEED = 0.02         # velocidade radial por frame (ajustar)
COLLECTOR_RADIUS_INIT = 3.0
COLLECTOR_ANGULAR_SPEED = math.radians(8)  # por tecla
FPS = 60

# Objetivos
OBJECTIVES = ['TEMPO', 'ENCHER', 'ZERAR']  # suporte simples

# -------- UTILIDADES --------
def current_milli():
    return int(round(time.time() * 1000))

# flags globais de teclas
key_up_pressed = False
key_down_pressed = False
key_left_pressed = False
key_right_pressed = False

# -------- CLASSES --------
class Item:
    def __init__(self, ring_index, sector_index):
        # ring_index: 0 = center, RINGS-1 = outermost
        self.ring = ring_index
        self.sector = sector_index
        # continuous polar coordinates
        self.radius = (ring_index + 0.5) * (OUTER_RADIUS / RINGS)
        self.angle = (sector_index + 0.5) * (2 * math.pi / SECTORS)
        self.collected = False

    def update(self):
        # move radially inward
        self.radius -= ITEM_SPEED
        if self.radius <= 0.15:
            # reached center -> missed
            return False
        return True

class Game:
    def __init__(self):
        self.items = []
        self.last_spawn = current_milli()
        self.spawn_interval = SPAWN_INTERVAL
        self.collector_angle = 0.0
        self.collector_radius = COLLECTOR_RADIUS_INIT
        self.score = 0
        self.lives = 3
        self.capacity = 10
        self.collected_count = 0
        self.running = False
        self.start_time = None
        self.time_limit = 60  # seg (para modo TEMPO)
        self.objective = None
        # camera params
        self.cam_rot_x = 20.0
        self.cam_rot_y = -30.0
        self.cam_distance = 20.0
        # textures placeholder
        self.check_tex = None
        # camera follow
        self.cam_yaw = 0.0
        self.cam_pitch = 30.0
        self.cam_distance = 12.0

        self.cam_target_pos = np.array([0.0, 1.5, 0.0])
        # coloca a camera inicialmente atrás da nave (evita começar em 0,0,0)
        init_behind = 4.0
        init_height = 3.0
        # nave inicial (collector_angle = 0, collector_radius = ... )
        ship_x = self.collector_radius * math.cos(self.collector_angle)
        ship_z = self.collector_radius * math.sin(self.collector_angle)
        self.cam_current_pos = np.array([ship_x - init_behind, 1.5 + init_height, ship_z])

    def start(self, objective='TEMPO'):
        self.objective = objective
        self.score = 0
        self.lives = 3
        self.collected_count = 0
        self.items = []
        self.start_time = current_milli()
        self.running = True
        print("Jogo iniciado. Objetivo:", objective)

    def update_camera(self):
        # posição da nave
        ship_dir = self.collector_angle
        ship_x = self.collector_radius * math.cos(ship_dir)
        ship_z = self.collector_radius * math.sin(ship_dir)
        ship_y = 1.5

        self.cam_target_pos = np.array([ship_x, ship_y, ship_z])

        # direção para onde a nave OLHA (vetor unitário)
        look = np.array([math.cos(ship_dir), 0.0, math.sin(ship_dir)])
        look_y = 0.15   # leve inclinação (não usado diretamente no vetor look)

        # configuração de enquadramento (ajuste se quiser ver mais/menos da nave)
        behind_distance = 4.0     # distância atrás da nave
        height_above = 3.0        # altura acima da nave
        offset_up = 0.8           # deslocamento extra vertical

        desired = np.array([
            ship_x - look[0] * behind_distance,
            ship_y + height_above + offset_up,
            ship_z - look[2] * behind_distance
        ])

        # Se por algum motivo o desired ficar à frente da nave (dot < 0), força ficar atrás
        # vetor da nave -> desired
        v_ship_to_desired = desired - np.array([ship_x, ship_y, ship_z])
        # se a projeção em look for positiva, desired está À FRENTE; queremos negativa (atrás)
        proj = np.dot(v_ship_to_desired, look)
        if proj > 0.1:
            # reposiciona desired atrás
            desired = np.array([
                ship_x - look[0] * behind_distance,
                ship_y + height_above + offset_up,
                ship_z - look[2] * behind_distance
            ])

        # suavização (lerp)
        self.cam_current_pos = self.cam_current_pos * 0.85 + desired * 0.15

        # segurança: não deixar câmera abaixo do chão
        if self.cam_current_pos[1] < 1.0:
            self.cam_current_pos[1] = 1.0

        # segurança adicional: se a câmera ficar extremamente próxima da nave,
        # empurra um pouco pra trás para garantir que a nave apareça
        dist = np.linalg.norm(self.cam_current_pos - np.array([ship_x, ship_y, ship_z]))
        min_dist = 1.2
        if dist < min_dist:
            # move ao longo do vetor contrário ao look para manter distância mínima
            self.cam_current_pos = np.array([ship_x, ship_y, ship_z]) - look * min_dist
            self.cam_current_pos[1] = max(self.cam_current_pos[1], ship_y + 1.0)




    def spawn_item(self):
        # spawn at outer ring, random sector
        sector = random.randrange(SECTORS)
        ring = RINGS - 1
        self.items.append(Item(ring, sector))

    def update(self):
        global key_up_pressed, key_down_pressed, key_left_pressed, key_right_pressed

        angular_speed = COLLECTOR_ANGULAR_SPEED * 0.4
        radial_speed = 0.05

        # movimento angular
        if key_left_pressed:
            self.collector_angle -= angular_speed
        if key_right_pressed:
            self.collector_angle += angular_speed

        # movimento radial
        if key_up_pressed:
            self.collector_radius = min(OUTER_RADIUS - 0.5, self.collector_radius + radial_speed)
        if key_down_pressed:
            self.collector_radius = max(0.5, self.collector_radius - radial_speed)


        if not self.running:
            return
        now = current_milli()
        # spawn
        if now - self.last_spawn > self.spawn_interval:
            self.spawn_item()
            self.last_spawn = now

        # update items
        new_items = []
        for it in self.items:
            alive = it.update()
            # check collision with collector
            if not it.collected and abs(it.radius - self.collector_radius) < 0.2:
                # angular difference normalized
                diff = abs((it.angle - self.collector_angle + math.pi) % (2*math.pi) - math.pi)
                if diff < (math.pi / SECTORS) * 1.2:
                    # collected
                    it.collected = True
                    self.score += 10
                    self.collected_count += 1
                    # capacity mode effect
                    print("Coletado! pontuação:", self.score)
                    continue  # don't keep the item
            if not alive:
                # missed
                self.lives -= 1
                print("Perdeu item! vidas:", self.lives)
                continue
            if not it.collected:
                new_items.append(it)
        self.items = new_items

        # check objectives
        if self.objective == 'TEMPO':
            elapsed = (now - self.start_time) / 1000.0
            if elapsed >= self.time_limit:
                self.running = False
                print("Tempo esgotado. Pontuação:", self.score)
        elif self.objective == 'ENCHER':
            if self.collected_count >= self.capacity:
                self.running = False
                print("Capacidade cheia! Pontuação:", self.score)
        elif self.objective == 'ZERAR':
            if self.lives <= 0 or self.score < 0:
                self.running = False
                print("Jogo terminou (zerar). Pontuação:", self.score)

game = Game()

# -------- RENDERING / OPENGL SETUP --------
def init_gl():
    glClearColor(0.02, 0.02, 0.05, 1.0)
    glEnable(GL_DEPTH_TEST)
    glShadeModel(GL_SMOOTH)

    # luz
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    ambient = [0.2, 0.2, 0.25, 1.0]
    diffuse = [0.9, 0.9, 0.9, 1.0]
    specular = [1.0, 1.0, 1.0, 1.0]
    pos = [5.0, 10.0, 10.0, 1.0]
    glLightfv(GL_LIGHT0, GL_AMBIENT, ambient)
    glLightfv(GL_LIGHT0, GL_DIFFUSE, diffuse)
    glLightfv(GL_LIGHT0, GL_SPECULAR, specular)
    glLightfv(GL_LIGHT0, GL_POSITION, pos)

    # material
    glMaterialfv(GL_FRONT, GL_SPECULAR, [0.8,0.8,0.8,1.0])
    glMaterialfv(GL_FRONT, GL_SHININESS, 50.0)

    # textura simples gerada
    game.check_tex = gen_check_texture()

def gen_check_texture(size=64):
    data = np.zeros((size, size, 3), dtype=np.uint8)
    for y in range(size):
        for x in range(size):
            if ((x // 8) % 2) ^ ((y // 8) % 2):
                data[y,x] = [255, 215, 0]  # dourado
            else:
                data[y,x] = [20, 20, 80]
    tex_id = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex_id)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, size, size, 0, GL_RGB, GL_UNSIGNED_BYTE, data)
    glBindTexture(GL_TEXTURE_2D, 0)
    return tex_id

# desenha grid circular (apenas linhas)
def draw_grid():
    glDisable(GL_LIGHTING)
    glColor3f(0.35, 0.35, 0.35)
    # rings
    for i in range(1, RINGS+1):
        r = (i) * (OUTER_RADIUS / RINGS)
        glBegin(GL_LINE_LOOP)
        for s in range(64):
            a = 2*math.pi*s/64.0
            glVertex3f(r*math.cos(a), 0.0, r*math.sin(a))
        glEnd()
    # radial lines (sectors)
    for s in range(SECTORS):
        a = 2*math.pi*s/SECTORS
        glBegin(GL_LINES)
        glVertex3f(0.0, 0.0, 0.0)
        glVertex3f(OUTER_RADIUS*math.cos(a), 0.0, OUTER_RADIUS*math.sin(a))
        glEnd()
    glEnable(GL_LIGHTING)

def draw_items():
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, game.check_tex)
    for it in game.items:
        glPushMatrix()
        x = it.radius * math.cos(it.angle)
        z = it.radius * math.sin(it.angle)
        y = 0.3
        glTranslatef(x, y, z)
        # orient to camera (optional)
        # draw sphere with texture by using gluQuadric
        quad = gluNewQuadric()
        gluQuadricTexture(quad, GL_TRUE)
        glColor3f(1.0, 1.0, 1.0)
        gluSphere(quad, 0.25, 16, 8)
        gluDeleteQuadric(quad)
        glPopMatrix()
    glBindTexture(GL_TEXTURE_2D, 0)
    glDisable(GL_TEXTURE_2D)

def draw_collector():
    glPushMatrix()
    x = game.collector_radius * math.cos(game.collector_angle)
    z = game.collector_radius * math.sin(game.collector_angle)
    y = 0.2
    glTranslatef(x, y, z)
    # rotate so it faces outward
    ang_deg = -math.degrees(game.collector_angle) + 90
    glRotatef(ang_deg, 0, 1, 0)
    glScalef(0.6, 0.6, 0.9)
    # render a simple capsule/cylinder + cone
    glDisable(GL_TEXTURE_2D)
    glColor3f(0.2, 0.6, 1.0)
    quad = gluNewQuadric()
    glPushMatrix()
    glTranslatef(0, 0.25, 0)
    gluCylinder(quad, 0.4, 0.3, 0.4, 16, 4)
    glPopMatrix()
    glPushMatrix()
    glTranslatef(0, 0.65, 0.0)
    glRotatef(-90, 1, 0, 0)
    glutSolidCone(0.3, 0.4, 10, 2)
    glPopMatrix()
    gluDeleteQuadric(quad)
    glEnable(GL_TEXTURE_2D)
    glPopMatrix()

def draw_hud():
    glDisable(GL_LIGHTING)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix(); glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix(); glLoadIdentity()

    # draw text
    def draw_text(x,y, text):
        glRasterPos2f(x, y)
        for ch in text:
            glutBitmapCharacter(GLUT_BITMAP_HELVETICA_18, ord(ch))

    # show score, lives, time
    draw_text(10, WINDOW_H - 25, f"Score: {game.score}")
    draw_text(10, WINDOW_H - 45, f"Vidas: {game.lives}")
    if game.running and game.objective == 'TEMPO':
        elapsed = (current_milli() - game.start_time)/1000.0
        draw_text(200, WINDOW_H - 25, f"Tempo: {elapsed:.1f}/{game.time_limit}")

    # objective
    draw_text(10, WINDOW_H - 65, f"Objetivo: {game.objective}")

    # menu if not running
    if not game.running:
        draw_text(WINDOW_W//2 - 100, WINDOW_H - 100, "Pressione 1: TEMPO  2: ENCHER  3: ZERAR  (ESC sai)")

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_LIGHTING)

def display():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    # camera transform
    # position camera in spherical coords relative to center
    # atualiza câmera baseada na nave
    game.update_camera()

    cx, cy, cz = game.cam_current_pos
    look_x = math.cos(game.collector_angle)
    look_z = math.sin(game.collector_angle)

    # olhar alguns passos à frente da nave (não muito longe)
    target = game.cam_target_pos

    glLoadIdentity()
    gluLookAt(
        cx, cy, cz,
        target[0], target[1], target[2],
        0, 1, 0
    )

    # scene ground
    glDisable(GL_LIGHTING)
    glColor3f(0.06, 0.06, 0.12)
    glBegin(GL_QUADS)
    glVertex3f(-OUTER_RADIUS*1.2, -0.01, -OUTER_RADIUS*1.2)
    glVertex3f(OUTER_RADIUS*1.2, -0.01, -OUTER_RADIUS*1.2)
    glVertex3f(OUTER_RADIUS*1.2, -0.01, OUTER_RADIUS*1.2)
    glVertex3f(-OUTER_RADIUS*1.2, -0.01, OUTER_RADIUS*1.2)
    glEnd()
    glEnable(GL_LIGHTING)

    print("cam:", game.cam_current_pos, "ship:", game.cam_target_pos, "dist:", np.linalg.norm(game.cam_current_pos - game.cam_target_pos))

    # draw grid, items and collector
    draw_grid()
    draw_items()
    draw_collector()

    # HUD
    draw_hud()

    glutSwapBuffers()

def reshape(w,h):
    global WINDOW_W, WINDOW_H
    WINDOW_W, WINDOW_H = w, h
    glViewport(0,0,w,h)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(45.0, float(w)/float(h), 0.1, 200.0)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()

# -------- INPUT HANDLERS --------
key_state = {}
mouse_last = None

def keyboard(key, x, y):
    ch = key.decode('utf-8')
    if ch == '\x1b':  # ESC
        print("Saindo...")
        sys.exit(0)
    if ch == '1':
        game.start('TEMPO')
    if ch == '2':
        game.start('ENCHER')
    if ch == '3':
        game.start('ZERAR')
    if ch == '+':
        game.cam_distance = max(5.0, game.cam_distance - 1.0)
    if ch == '-':
        game.cam_distance += 1.0

def special_key(key, x, y):
    global key_up_pressed, key_down_pressed, key_left_pressed, key_right_pressed
    if key == GLUT_KEY_LEFT:
        key_left_pressed = True
    elif key == GLUT_KEY_RIGHT:
        key_right_pressed = True
    elif key == GLUT_KEY_UP:
        key_up_pressed = True
    elif key == GLUT_KEY_DOWN:
        key_down_pressed = True

def special_up(key, x, y):
    global key_up_pressed, key_down_pressed, key_left_pressed, key_right_pressed
    if key == GLUT_KEY_LEFT:
        key_left_pressed = False
    elif key == GLUT_KEY_RIGHT:
        key_right_pressed = False
    elif key == GLUT_KEY_UP:
        key_up_pressed = False
    elif key == GLUT_KEY_DOWN:
        key_down_pressed = False


def keyboard_up(key, x, y):
    pass

def mouse(button, state, x, y):
    global mouse_last
    if button == 3:  # scroll up
        game.cam_distance = max(5, game.cam_distance - 1)
    if button == 4:  # scroll down
        game.cam_distance += 1

    if button == GLUT_LEFT_BUTTON:
        if state == GLUT_DOWN:
            mouse_last = (x, y)
        else:
            mouse_last = None

def motion(x, y):
    global mouse_last
    if mouse_last is not None:
        dx = x - mouse_last[0]
        dy = y - mouse_last[1]

        game.cam_yaw += dx * 0.3
        game.cam_pitch -= dy * 0.2

        # limita o pitch para não virar
        game.cam_pitch = max(5, min(80, game.cam_pitch))

        mouse_last = (x, y)

# -------- TIMER/IDLE --------
def timer_func(val):
    # game step
    game.update()
    glutPostRedisplay()
    glutTimerFunc(int(1000 / FPS), timer_func, 0)

# ---------- MAIN ----------
def main():
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGBA | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_W, WINDOW_H)
    glutCreateWindow(b"Coleta de Estrelas - Grade Circular (Trabalho CG)")
    init_gl()
    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutKeyboardUpFunc(keyboard_up)
    glutSpecialFunc(special_key)
    glutSpecialUpFunc(special_up)
    glutMouseFunc(mouse)
    glutMotionFunc(motion)
    glutTimerFunc(int(1000/FPS), timer_func, 0)
    print("Controles: setas ←/→ mover coletor angularmente, ↑/↓ mudar raio do coletor.")
    print("Pressione 1 (TEMPO), 2 (ENCHER) ou 3 (ZERAR) para iniciar.")
    glutMainLoop()

if __name__ == "__main__":
    main()
