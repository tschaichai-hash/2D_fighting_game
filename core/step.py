from dataclasses import replace
import config


def get_direction(inputs):
    right = 1 if inputs & config.INPUT_RIGHT else 0
    left = 1 if inputs & config.INPUT_LEFT else 0
    return right - left


def move_x(x, inputs):
    x = x + get_direction(inputs) * config.MOVE_SPEED
    return max(0, min(x, config.INTERNAL_WIDTH - config.FIGHTER_WIDTH))


def update_fighter(fighter, inputs):
    direction = get_direction(inputs)

    facing = direction if direction != 0 else fighter.facing

    action = "walk" if direction != 0 else "idle"

    action_frame = fighter.action_frame + 1 if action == fighter.action else 0

    return replace(
        fighter,
        x=move_x(fighter.x, inputs),
        facing=facing,
        action=action,
        action_frame=action_frame,
    )