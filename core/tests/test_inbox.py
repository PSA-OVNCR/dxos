# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Tên bước trong hộp việc lấy từ BPMN gốc của phiên bản đã ghim: bản deploy lên Flowable không mang ``name``
(``render_bpmn``).

Chạy ``inbox`` thật trên kết nối và Flowable giả; bản sống ở ``integration/test_workflow_api.py``.
"""

import hashlib
import json
import uuid
from types import SimpleNamespace

from dxos_core.records.service import Ctx
from dxos_core.registry.bpmn import parse_bpmn, render_bpmn
from dxos_core.workflow.flowable import FlowTask
from dxos_core.workflow.service import inbox
from helpers.files import FILES
from helpers.manifests import P, raw

APP = "test-flow"
XML = (FILES.parent / "bpmn/test-review.bpmn").read_text(encoding="utf-8")
DEPLOYED = hashlib.sha256(
    render_bpmn(parse_bpmn(XML.encode(), app_id=APP, seal_end="approved"))).hexdigest()


class FakeConn:
    """Bảng ``apps`` (0.1.0 đã ghim, 0.2.0 đang chạy), ``app_files``, ``app_deployments`` và một bản ghi."""

    def __init__(self, xml: str = XML, deployed: str = DEPLOYED) -> None:
        self.xml = {"0.1.0": xml, "0.2.0": XML.replace('name="Xem xét"', 'name="Tên của bản mới"')}
        self.deployed = deployed
        self.record = {"id": uuid.uuid4(), "collection": "doc", "owner_sub": "a1", "wf_instance_id": "i1",
                       "wf_app_version": "0.1.0"}

    async def fetchval(self, sql, *args):
        if "app_files" in sql:
            return self.xml[args[1]]
        assert "FROM apps" in sql, sql
        doc = raw(APP)
        doc["app"]["version"] = "0.2.0" if "status='ACTIVE'" in sql else args[1]
        return json.dumps(doc)

    async def fetchrow(self, sql, *args):
        assert "app_deployments" in sql, sql
        return {"rendered_sha256": self.deployed}

    async def fetch(self, sql, *args):
        assert "core.records" in sql, sql
        return [self.record]


async def names(conn: FakeConn) -> list[str]:
    async def list_tasks(groups, prefix):
        return [FlowTask(id="t1", task_key="review", name="", process_instance_id="i1",
                         process_definition_key=f"{APP}.review", assignee=None, created="")]

    deps = SimpleNamespace(flowable=SimpleNamespace(list_tasks=list_tasks), models={})
    ctx = Ctx(conn=conn, principal=P("r1", [f"app:{APP}:reviewer"]), hmac_key=b"k", timezone="UTC")
    return [t["name"] for t in (await inbox(ctx, deps, APP, "me"))["items"]]


async def test_task_name_comes_from_the_bpmn_version_the_record_is_pinned_to():
    assert await names(FakeConn()) == ["Xem xét"]


async def test_inbox_still_lists_tasks_when_the_names_cannot_be_read():
    """Tên chỉ để hiển thị: bản deploy lệch (``workflow-model-mismatch``) hay BPMN hỏng không chặn gì."""
    assert await names(FakeConn(deployed="0" * 64)) == [""]
    assert await names(FakeConn(xml="<khong-phai-bpmn/>")) == [""]
