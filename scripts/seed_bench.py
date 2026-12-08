"""压测数据准备：创建独立压测班、账号、语料与一条可查询提交。

语料默认 40 篇 × 500 行 = 20000 个片段，用于放大检索扫描成本。
用法：
  python scripts/seed_bench.py            # 写入
  python scripts/seed_bench.py --clean    # 清理压测数据
"""
import argparse
import json
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import (
    Assignment,
    Material,
    MaterialChunk,
    SchoolClass,
    Submission,
    User,
    WrongQuestion,
)

CLASS_ID = "cls-bench"
USER_ID = "u-bench"
USERNAME = "student_bench"
PASSWORD = "Campus@123"
PREFIX = "压测语料-"
ASSIGNMENT_TITLE = "压测作业：求根公式"


def clean():
    material_ids = [row[0] for row in db.session.query(Material.id).filter(Material.title.like(f"{PREFIX}%"))]
    if material_ids:
        MaterialChunk.query.filter(MaterialChunk.material_id.in_(material_ids)).delete(
            synchronize_session=False
        )
        Material.query.filter(Material.id.in_(material_ids)).delete(synchronize_session=False)
    assignments = Assignment.query.filter_by(class_id=CLASS_ID, title=ASSIGNMENT_TITLE).all()
    assignment_ids = [item.id for item in assignments]
    if assignment_ids:
        Submission.query.filter(Submission.assignment_id.in_(assignment_ids)).delete(
            synchronize_session=False
        )
        Assignment.query.filter(Assignment.id.in_(assignment_ids)).delete(synchronize_session=False)
    WrongQuestion.query.filter_by(class_id=CLASS_ID).delete(synchronize_session=False)
    Submission.query.filter_by(class_id=CLASS_ID).delete(synchronize_session=False)
    User.query.filter_by(id=USER_ID).delete(synchronize_session=False)
    SchoolClass.query.filter_by(id=CLASS_ID).delete(synchronize_session=False)
    db.session.commit()
    print("压测数据已清理")


def seed(materials, chunks_per_material):
    if SchoolClass.query.get(CLASS_ID) is None:
        db.session.add(SchoolClass(id=CLASS_ID, name="压测班"))
        db.session.flush()
    if User.query.filter_by(username=USERNAME).first() is None:
        db.session.add(
            User(
                id=USER_ID,
                username=USERNAME,
                password_hash=generate_password_hash(PASSWORD),
                display_name="压测学生",
                role="student",
                class_id=CLASS_ID,
                avatar="🧪",
            )
        )
        db.session.flush()

    existing = Material.query.filter_by(class_id=CLASS_ID).filter(Material.title.like(f"{PREFIX}%")).count()
    assignment = Assignment.query.filter_by(class_id=CLASS_ID, title=ASSIGNMENT_TITLE).first()
    if assignment is None:
        assignment = Assignment(
            class_id=CLASS_ID,
            subject="数学",
            title=ASSIGNMENT_TITLE,
            description="用求根公式解 x²-5x+6=0，写出判别式与两个根。",
            deadline=datetime.utcnow() + timedelta(days=30),
            created_by=USER_ID,
        )
        db.session.add(assignment)
        db.session.flush()

    if existing:
        print(f"压测语料已存在：{existing} 篇")
    else:
        now = datetime.utcnow()
        material_rows = []
        for index in range(materials):
            lines = [
                f"{index}-{line} 求根公式 判别式 一元二次方程 压测语料，用于放大检索扫描成本。"
                for line in range(chunks_per_material)
            ]
            material_rows.append(
                {
                    "class_id": CLASS_ID,
                    "subject": "数学",
                    "title": f"{PREFIX}{index:03d}",
                    "content": "\n".join(lines),
                    "created_by": USER_ID,
                    "created_at": now,
                }
            )
        db.session.bulk_insert_mappings(Material, material_rows)
        db.session.flush()
        material_ids = [
            row[0]
            for row in db.session.query(Material.id)
            .filter(Material.class_id == CLASS_ID)
            .filter(Material.title.like(f"{PREFIX}%"))
            .all()
        ]
        chunks = []
        for material_id in material_ids:
            for line in range(chunks_per_material):
                chunks.append(
                    {
                        "material_id": material_id,
                        "class_id": CLASS_ID,
                        "subject": "数学",
                        "chunk_no": line + 1,
                        "text": f"{material_id}-{line} 求根公式 判别式 一元二次方程 压测语料。",
                    }
                )
        db.session.bulk_insert_mappings(MaterialChunk, chunks)
        db.session.commit()
        print(f"已写入 {len(material_ids)} 篇语料、{len(chunks)} 个片段")

    submission = Submission.query.filter_by(
        assignment_id=assignment.id, student_id=USER_ID, idempotency_key="bench-seed-submission"
    ).first()
    if submission is None:
        submission = Submission(
            assignment_id=assignment.id,
            student_id=USER_ID,
            class_id=CLASS_ID,
            content="Δ=25-24=1，x=(5±1)/2，x₁=3，x₂=2。",
            status="graded",
            ai_score=88,
            ai_comment="压测种子提交",
            ai_evidence="[]",
            idempotency_key="bench-seed-submission",
            graded_at=datetime.utcnow(),
        )
        db.session.add(submission)
        db.session.commit()
    print(
        json.dumps(
            {
                "class_id": CLASS_ID,
                "username": USERNAME,
                "password": PASSWORD,
                "assignment_id": assignment.id,
                "submission_id": submission.id,
            },
            ensure_ascii=False,
        )
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--materials", type=int, default=40)
    parser.add_argument("--chunks", type=int, default=500, dest="chunks_per_material")
    parser.add_argument("--clean", action="store_true")
    args = parser.parse_args()
    app = create_app()
    with app.app_context():
        db.create_all()
        if args.clean:
            clean()
        else:
            seed(args.materials, args.chunks_per_material)


if __name__ == "__main__":
    main()
