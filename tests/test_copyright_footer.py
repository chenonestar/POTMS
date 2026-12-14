"""版权署名页脚：该出现的地方出现，不该出现的地方不出现。

2026-12-14 业务方定下署名主体 cyx_98 / 年份 2026 / 保留所有权利。

这一批本身没什么判据可言，但有一条值得钉住：**打印件上不许出现它**。
export/print.html 与 batch_print.html 不继承 base.html，所以现在天然是干净的
——而「不继承」这件事没有任何东西守着，谁哪天顺手给打印模板加上
`{% extends "base.html" %}`（看起来是件好事：统一样式），软件版权行就会印到
一张带本人手写签名的领用凭证上。归档进卷宗的是凭证，不是软件。

所以这个文件里真正有用的是后两条反向用例，不是前两条。
"""
import re
import sqlite3

import pytest

from config import Config
from conftest import valid_id

_CSRF = re.compile(r'name="csrf-token" content="([^"]+)"')

# 整句，不是「cyx_98」四个字——后者将来可能出现在别处（提交者、路径），
# 整页找短字符串是第 3 条那个坑。
FOOTER = "© 2026 cyx_98　保留所有权利。"


@pytest.fixture()
def cl(tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "DATABASE", str(tmp_path / "t.db"))
    up = tmp_path / "up"; up.mkdir()
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(up))
    monkeypatch.setattr(Config, "EXPORT_FOLDER", str(tmp_path / "exp"))
    monkeypatch.setattr(Config, "BACKUP_FOLDER", str(tmp_path / "bak"))
    import database
    database.init_db(); database.run_migrations(); database.seed_data()
    db = sqlite3.connect(Config.DATABASE)
    db.execute(
        "INSERT INTO personnel_filing (id,surname,given_name,gender,birth_date,id_number,"
        "residence,political_status,work_unit,position_or_title,supervisor_unit,status,operator) "
        "VALUES (1,'张','三','男','19900101',?,'浙江宁波市鄞州区','群众','总部','科长',"
        "'人事处','active','admin')", (valid_id(1),))
    db.execute(
        "INSERT INTO travel_details (id,personnel_filing_id,unit,department,name,position,"
        "id_number,destination_passport,intended_cert_type,category,travel_dates,"
        "approval_date,need_new_passport,operator) "
        "VALUES (1,1,'总部','技术部','张三','科长',?,'中国香港','02','01',"
        "'2027/01/05-2027/01/12','20261201','否','admin')", (valid_id(1),))
    db.commit(); db.close()
    from app import create_app
    c = create_app().test_client()
    return c


def _login(c):
    tok = _CSRF.search(c.get("/login").get_data(as_text=True)).group(1)
    c.post("/login", data={"username": "admin", "password": "admin123",
                           "csrf_token": tok})
    return c


def test_the_login_page_carries_the_notice(cl):
    """登录页就有——它继承 base.html 的未登录分支，也是第一眼看到的那一屏。"""
    r = cl.get("/login")
    assert r.status_code == 200
    assert FOOTER in r.get_data(as_text=True)


def test_an_authenticated_page_carries_the_notice(cl):
    """登录后的页面也有。页脚放在 {% endif %} 之外就是为了两边都覆盖。"""
    r = _login(cl).get("/")
    assert r.status_code == 200
    assert FOOTER in r.get_data(as_text=True)


# ===========================================================================
# 反向：凭证与错误页上不许出现
# ===========================================================================
def test_the_printed_voucher_does_not_carry_it(cl):
    """**打印件上不许出现。** 这一条是这个文件存在的理由。

    那张纸带本人手写签名、要归档进卷宗，上面印一行软件版权没有道理。
    现在 export/print.html 不继承 base.html，所以天然干净——但「不继承」
    没有任何东西守着，哪天有人为了统一样式顺手加上 extends，这条就会红。
    """
    c = _login(cl)
    r = c.get("/print/travel/1")
    # 先断 200：URL 写错取回 404 页时，「页脚不在上面」永远成立（第 23 条）
    assert r.status_code == 200, f"没取到打印件页，下面的断言不成立：{r.status_code}"
    body = r.get_data(as_text=True)
    assert "张三" in body, "取到的不是这张申请的打印件"
    assert FOOTER not in body, "软件版权行印到签字凭证上了"


def test_the_batch_print_sheet_does_not_carry_it(cl):
    """批量打印同理——与上一条是「找同类」（第 6 条），两张纸一个性质。"""
    c = _login(cl)
    # 这条路由要 ?ids=，不给就 flash 一句并 302 回去——第一版漏了，
    # 幸亏那句 assert 200 拦住了，否则「页脚不在上面」在重定向响应上永远成立。
    r = c.get("/print/batch/travel?ids=1")
    assert r.status_code == 200, f"没取到批量打印页：{r.status_code}"
    body = r.get_data(as_text=True)
    assert "张三" in body, "取到的不是批量打印页"
    assert FOOTER not in body


def test_the_error_pages_do_not_carry_it(cl):
    """错误页也不继承 base，顺手钉住，免得将来改错误页时把它带进去。"""
    r = _login(cl).get("/nope-this-does-not-exist")
    assert r.status_code == 404
    body = r.get_data(as_text=True)
    assert "您访问的页面不存在或已被移除" in body, "取到的不是本系统的 404 页"
    assert FOOTER not in body
