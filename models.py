from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String,Boolean,Text
from sqlalchemy.orm import relationship

from database import Base

fine_amount = Column(Integer, default=0, nullable=False)

class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    author = Column(String, nullable=False)
    image_url = Column(String, nullable=True)
    copies = Column(Integer, nullable=False, default=1)
    

    borrowings = relationship("Borrowing", back_populates="book")

    @property
    def on_loan(self):
        return sum(1 for b in self.borrowings if b.returned_at is None)

    @property
    def available(self):
        return self.copies - self.on_loan


class Member(Base):
    __tablename__ = "members"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    phone = Column(String, nullable=True)

    borrowings = relationship("Borrowing", back_populates="member")

    @property
    def on_loan(self):
        return sum(1 for b in self.borrowings if b.returned_at is None)


class Borrowing(Base):
    __tablename__ = "borrowings"

    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    borrowed_at = Column(DateTime, nullable=False, default=datetime.now)
    due_at = Column(DateTime, nullable=False)
    returned_at = Column(DateTime, nullable=True)

    book = relationship("Book", back_populates="borrowings")
    member = relationship("Member", back_populates="borrowings")
    fine_amount = Column(Integer, default=0, nullable=False)

    @property
    def is_overdue(self):
        return self.returned_at is None and datetime.now() > self.due_at



class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)

    title = Column(String(150), nullable=False)

    message = Column(Text, nullable=False)

    notification_type = Column(
        String(30),
        default="info"
    )

    is_read = Column(
        Boolean,
        default=False
    )

    unique_key = Column(
        String(255),
        unique=True,
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )
