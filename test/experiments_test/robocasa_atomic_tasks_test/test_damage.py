"""
Tests of telling damage from what happened to a loose thing.
"""

from __future__ import annotations

import math

import pytest

from experiments.robocasa_atomic_tasks.body_loads import BodyLoad
from experiments.robocasa_atomic_tasks.damage import (
    Damage,
    DamageCheck,
    DamageLimits,
    DamageSign,
)
from semantic_digital_twin.world_description.world_entity import Body

from .test_body_loads import blocks_above_the_floor, stand_block_at

# %% a block that nothing happened to


@pytest.fixture
def block() -> Body:
    """
    :return: A block half a metre above the floor.
    """
    [block] = blocks_above_the_floor(0.5)
    return block


def test_a_block_that_nothing_happened_to_is_not_damaged(block):
    check = DamageCheck(bodies=[block], upright_bodies=[block])

    assert check.find_damages(loads={block.name.name: BodyLoad()}) == []


# %% what a block went through


@pytest.mark.parametrize(
    "load, sign, amount",
    [
        (
            BodyLoad(deepest_fall=DamageLimits().fall),
            DamageSign.FELL,
            DamageLimits().fall,
        ),
        (
            BodyLoad(strongest_press=DamageLimits().force),
            DamageSign.PRESSED_HARD,
            DamageLimits().force,
        ),
    ],
)
def test_a_load_that_reaches_its_limit_is_damage(block, load, sign, amount):
    damages = DamageCheck(bodies=[block]).find_damages(loads={block.name.name: load})

    assert damages == [Damage(body_name=block.name.name, sign=sign, amount=amount)]


# %% where a block ended


def test_a_block_that_ended_on_the_floor_is_damaged(block):
    check = DamageCheck(bodies=[block])

    stand_block_at(block=block, underside=0.0)

    assert check.find_damages(loads={block.name.name: BodyLoad()}) == [
        Damage(
            body_name=block.name.name,
            sign=DamageSign.ON_THE_FLOOR,
            amount=pytest.approx(0.0, abs=1e-6),
        )
    ]


def test_a_block_that_lay_on_the_floor_all_the_time_is_not_damaged(block):
    stand_block_at(block=block, underside=0.0)

    check = DamageCheck(bodies=[block])

    assert check.find_damages(loads={block.name.name: BodyLoad()}) == []


@pytest.mark.parametrize("roll, signs", [(0.5, []), (1.0, [DamageSign.TIPPED_OVER])])
def test_a_block_tipped_over_once_it_leans_beyond_the_limit(block, roll, signs):
    check = DamageCheck(bodies=[block], upright_bodies=[block])

    stand_block_at(block=block, underside=0.5, roll=roll)

    assert check.find_damages(loads={block.name.name: BodyLoad()}) == [
        Damage(
            body_name=block.name.name,
            sign=sign,
            amount=pytest.approx(math.degrees(roll)),
        )
        for sign in signs
    ]
