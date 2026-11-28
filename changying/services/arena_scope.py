"""竞技场教师端数据范围：teacher 仅能看到自己任教班级的学生，admin 看全校学生."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select


def teacher_visible_students(implementation: Any, db: Any, u: Any, limit: int = 100) -> list[Any]:
    User = implementation.User
    SchoolClass = implementation.SchoolClass
    ClassStudent = implementation.ClassStudent
    q = select(User).where(User.school_id == u.school_id, User.role == "student")
    if getattr(u, "role", "") != "admin":
        own_students = (
            select(ClassStudent.student_id)
            .join(SchoolClass, SchoolClass.id == ClassStudent.class_id)
            .where(SchoolClass.school_id == u.school_id, SchoolClass.teacher_id == u.id)
        )
        q = q.where(User.id.in_(own_students))
    return list(db.scalars(q.order_by(User.id).limit(limit)).all())
