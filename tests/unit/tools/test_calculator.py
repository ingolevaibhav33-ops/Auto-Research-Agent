"""Tests for safe calculator."""
import pytest

from tools.calculator import CalculatorTool


@pytest.mark.asyncio
async def test_arithmetic():
    t = CalculatorTool()
    r = await t.execute({"expression": "2 + 3 * 4"})
    assert r.success
    assert r.data["result"] == 14.0


@pytest.mark.asyncio
async def test_rejects_unsafe():
    t = CalculatorTool()
    r = await t.execute({"expression": "__import__('os').system('ls')"})
    assert not r.success


@pytest.mark.asyncio
async def test_rejects_huge_pow():
    t = CalculatorTool()
    r = await t.execute({"expression": "2 ** 100000"})
    assert not r.success
