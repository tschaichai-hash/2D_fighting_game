"""素材檢查器 v2（組員專用）
檢查 sprite sheet 的格子大小、動畫順序、角色是否對齊。

用法：
  python sprite_viewer.py 圖片路徑 格數 [--size 寬x高] [--fps 速度]

例子：
  python sprite_viewer.py assets/characters/p1_walk.png 6
  python sprite_viewer.py assets/characters/p1_walk.png 8 --size 100x100
  （--size 沒寫就是 128x128；素材包不是 128 的話，用 --size 告訴它每格多大）

畫面上的線：
  黃線 = 所有格子裡「最低的腳底」，當作地面參考線
  藍線 = 格子的中心線
  紅框 = 這一格角色實際佔用的範圍

終端機會列出每一格的「腳底 y」和「中心 x」，數字差很多就代表沒對齊。
操作：空白鍵 暫停/繼續、← → 逐格切換、F 左右翻轉、G 顯示/隱藏輔助線、ESC 離開
"""
import argparse
import pygame

VIEW = 512   # 預覽區大約的邊長（像素）


def parse_size(text):
    try:
        w, h = text.lower().split("x")
        return int(w), int(h)
    except ValueError:
        raise SystemExit(f"--size 格式要像 128x128，你輸入的是：{text}")


def main():
    ap = argparse.ArgumentParser(description="Sprite sheet viewer")
    ap.add_argument("path")
    ap.add_argument("frames", type=int)
    ap.add_argument("--size", default="128x128")
    ap.add_argument("--fps", type=float, default=8.0)
    args = ap.parse_args()

    fw, fh = parse_size(args.size)
    pygame.init()
    sheet = pygame.image.load(args.path)
    w, h = sheet.get_size()
    print(f"圖片大小：{w} x {h}，每格設定：{fw} x {fh}，格數設定：{args.frames}")

    # 規格檢查
    ok = True
    if h != fh:
        ok = False
        print(f"[注意] 高度應為 {fh}，實際是 {h}")
    if w != fw * args.frames:
        ok = False
        print(f"[注意] 寬度應為 {fw * args.frames}，實際是 {w}")
        if w % fw == 0:
            print(f"        以每格 {fw} 寬計算，這張圖應該有 {w // fw} 格，你填的是 {args.frames}")
        else:
            print(f"        寬度 {w} 不是 {fw} 的整數倍，每格大小可能不是 {fw}，請確認素材包的說明")
    if ok:
        print("[規格正確]")

    scale = max(1, VIEW // max(fw, fh))
    vw, vh = fw * scale, fh * scale
    screen = pygame.display.set_mode((max(vw + 80, 560), vh + 150))
    pygame.display.set_caption(f"Sprite Viewer - {args.path}")
    font = pygame.font.Font(None, 26)
    clock = pygame.time.Clock()

    sheet = sheet.convert_alpha()
    imgs, boxes = [], []
    for i in range(args.frames):
        rect = pygame.Rect(i * fw, 0, fw, min(fh, h))
        if rect.right > w:
            print(f"[注意] 第 {i + 1} 格超出圖片範圍，只顯示前 {i} 格")
            break
        img = sheet.subsurface(rect)
        imgs.append(img)
        boxes.append(img.get_bounding_rect())   # 角色實際佔用的範圍（忽略透明處）
    if not imgs:
        print("沒有可用的格子，請檢查圖片和 --size")
        return

    print("\n格   腳底y  中心x  角色寬 角色高")
    for i, b in enumerate(boxes):
        print(f"{i + 1:>2}   {b.bottom:>4}   {b.centerx:>4}   {b.width:>4}   {b.height:>4}")
    feet = [b.bottom for b in boxes]
    centers = [b.centerx for b in boxes]
    print(f"\n腳底 y 最大差距：{max(feet) - min(feet)} px（站在地上的動作，越小越好）")
    print(f"中心 x 最大差距：{max(centers) - min(centers)} px（走路、待機應該很小；出拳踢腿會比較大，正常）\n")
    ground = max(feet)

    idx, timer = 0, 0.0
    paused, flip, grid = False, False, True
    running = True
    while running:
        dt = clock.tick(60) / 1000
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_SPACE:
                    paused = not paused
                elif e.key == pygame.K_f:
                    flip = not flip
                elif e.key == pygame.K_g:
                    grid = not grid
                elif e.key == pygame.K_RIGHT:
                    paused, idx = True, (idx + 1) % len(imgs)
                elif e.key == pygame.K_LEFT:
                    paused, idx = True, (idx - 1) % len(imgs)

        if not paused:
            timer += dt
            if timer >= 1 / args.fps:
                timer = 0
                idx = (idx + 1) % len(imgs)

        screen.fill((40, 40, 60))
        ox, oy = 40, 30
        pygame.draw.rect(screen, (60, 60, 90), (ox, oy, vw, vh))
        img = pygame.transform.scale(imgs[idx], (vw, imgs[idx].get_height() * scale))
        if flip:
            img = pygame.transform.flip(img, True, False)
        screen.blit(img, (ox, oy))
        if grid:
            b = boxes[idx]
            bx = (fw - b.right) if flip else b.x
            pygame.draw.rect(screen, (220, 70, 70), (ox + bx * scale, oy + b.y * scale, b.width * scale, b.height * scale), 1)
            pygame.draw.rect(screen, (255, 255, 255), (ox, oy, vw, vh), 1)
            gy = oy + ground * scale
            pygame.draw.line(screen, (255, 200, 0), (ox, gy), (ox + vw, gy), 1)
            cx = ox + vw // 2
            pygame.draw.line(screen, (0, 200, 255), (cx, oy), (cx, oy + vh), 1)

        b = boxes[idx]
        info = f"frame {idx + 1}/{len(imgs)}  foot_y={b.bottom}  center_x={b.centerx}  {'PAUSED' if paused else 'PLAY'}"
        screen.blit(font.render(info, True, (230, 230, 230)), (ox, oy + vh + 12))
        hint = "SPACE pause | <- -> step | F flip | G guides | ESC quit"
        screen.blit(font.render(hint, True, (160, 160, 180)), (ox, oy + vh + 42))
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
