from datetime import datetime, timedelta,date
from fastapi.staticfiles import StaticFiles

from fastapi import Depends, HTTPException, FastAPI, Form, Request
from fastapi.responses import RedirectResponse,HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import Base, engine, get_db
from models import Book, Borrowing, Member,Notification
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Library Management System")

app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)

templates = Jinja2Templates(directory="templates")


# Welcome starting page
@app.get("/")
def welcome(req: Request):
    return templates.TemplateResponse(
        request=req,
        name="welcome.html",
        context={}
    )


LOAN_DAYS = 1


FINE_PER_DAY = 5  # ₹5 per overdue day


def calculate_fine(due_at, check_time=None):
    check_time = check_time or datetime.now()

    overdue_days = max(0, (check_time.date() - due_at.date()).days)

    return overdue_days * FINE_PER_DAY


def go(url: str):
    # 303 makes the browser switch from POST to GET after a form submit
    return RedirectResponse(url, status_code=303)


@app.get("/")
def home():
    return go("/books")


# ---------------------------------------------------------------- BOOKS
@app.get("/books")
def list_books(req: Request, q: str = "", db: Session = Depends(get_db)):
    query = db.query(Book)
    if q:
        like = f"%{q}%"
        query = query.filter(Book.title.ilike(like) | Book.author.ilike(like))
    return templates.TemplateResponse(
        request=req,
        name="books.html",
        context={"books": query.order_by(Book.title).all(), "q": q},
    )


@app.get("/books/new")
def new_book_form(req: Request):
    return templates.TemplateResponse(
        request=req, name="book_form.html", context={"book": None, "error": None}
    )


@app.post("/books/new")
def create_book(
    req: Request,
    title: str = Form(...),
    author: str = Form(...),
    image_url: str = Form(""),
    copies: int = Form(1),
    db: Session = Depends(get_db),
):
    if copies < 1:
        form = {"title": title, "author": author, "image_url": image_url, "copies": copies}
        return templates.TemplateResponse(
            request=req,
            name="book_form.html",
            context={"book": form, "error": "A book needs at least 1 copy."},
        )

    db.add(
        Book(title=title.strip(), author=author.strip(),
             image_url=image_url.strip() or None, copies=copies)
    )
    db.commit()
    return go("/books")


@app.get("/books/{book_id}/edit")
def edit_book_form(book_id: int, req: Request, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if not book:
        return go("/books")
    return templates.TemplateResponse(
        request=req, name="book_form.html", context={"book": book, "error": None}
    )


@app.post("/books/{book_id}/edit")
def update_book(
    book_id: int,
    req: Request,
    title: str = Form(...),
    author: str = Form(...),
    image_url: str = Form(""),
    copies: int = Form(1),
    db: Session = Depends(get_db),
):
    book = db.get(Book, book_id)
    if not book:
        return go("/books")

    if copies < max(1, book.on_loan):
        return templates.TemplateResponse(
            request=req,
            name="book_form.html",
            context={
                "book": book,
                "error": f"Copies can't be below {max(1, book.on_loan)} ({book.on_loan} currently on loan).",
            },
        )

    book.title, book.author = title.strip(), author.strip()
    book.image_url, book.copies = image_url.strip() or None, copies
    db.commit()
    return go("/books")


@app.post("/books/{book_id}/delete")
def delete_book(book_id: int, req: Request, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if book:
        if book.borrowings:
            return templates.TemplateResponse(
                request=req,
                name="books.html",
                context={
                    "books": db.query(Book).order_by(Book.title).all(),
                    "q": "",
                    "error": f"“{book.title}” has loan history and can't be deleted.",
                },
            )
        db.delete(book)
        db.commit()
    return go("/books")

@app.get("/books/{book_id}")
def book_details(
    req: Request,
    book_id: int,
    db: Session = Depends(get_db)
):
    book = db.query(Book).filter(Book.id == book_id).first()

    if not book:
        raise HTTPException(
            status_code=404,
            detail="Book not found"
        )

    return templates.TemplateResponse(
        request=req,
        name="book_details.html",
        context={
            "book": book
        }
    )


# -------------------------------------------------------------- MEMBERS
@app.get("/members")
def list_members(req: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        request=req,
        name="members.html",
        context={"members": db.query(Member).order_by(Member.name).all()},
    )


@app.get("/members/new")
def new_member_form(req: Request):
    return templates.TemplateResponse(
        request=req, name="member_form.html", context={"member": None, "error": None}
    )


@app.post("/members/new")
def create_member(
    req: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        db.add(Member(name=name.strip(), email=email.strip().lower(),
                      phone=phone.strip() or None))
        db.commit()
        return go("/members")
    except IntegrityError:
        db.rollback()
        form = {"name": name, "email": email, "phone": phone}
        return templates.TemplateResponse(
            request=req,
            name="member_form.html",
            context={"member": form, "error": "A member with this email already exists."},
        )


@app.get("/members/{member_id}/edit")
def edit_member_form(member_id: int, req: Request, db: Session = Depends(get_db)):
    member = db.get(Member, member_id)
    if not member:
        return go("/members")
    return templates.TemplateResponse(
        request=req, name="member_form.html", context={"member": member, "error": None}
    )


@app.post("/members/{member_id}/edit")
def update_member(
    member_id: int,
    req: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    db: Session = Depends(get_db),
):
    member = db.get(Member, member_id)
    if not member:
        return go("/members")
    try:
        member.name, member.email = name.strip(), email.strip().lower()
        member.phone = phone.strip() or None
        db.commit()
        return go("/members")
    except IntegrityError:
        db.rollback()
        return templates.TemplateResponse(
            request=req,
            name="member_form.html",
            context={"member": member, "error": "A member with this email already exists."},
        )


@app.post("/members/{member_id}/delete")
def delete_member(member_id: int, req: Request, db: Session = Depends(get_db)):
    member = db.get(Member, member_id)
    if member:
        if member.borrowings:
            return templates.TemplateResponse(
                request=req,
                name="members.html",
                context={
                    "members": db.query(Member).order_by(Member.name).all(),
                    "error": f"{member.name} has loan history and can't be deleted.",
                },
            )
        db.delete(member)
        db.commit()
    return go("/members")


# -----------------------------------------------------------
# BORROWINGS

def borrowings_page(req: Request, db: Session, error: str | None = None):
    return templates.TemplateResponse(
        request=req,
        name="borrowings.html",
        context={
            "borrowings": db.query(Borrowing)
                .order_by(Borrowing.borrowed_at.desc())
                .all(),

            "books": [
                b for b in db.query(Book).order_by(Book.title).all()
                if b.available > 0
            ],

            "members": db.query(Member)
                .order_by(Member.name)
                .all(),

            "error": error,
            "today": datetime.now().date(),
            "fine_per_day": FINE_PER_DAY,
        },
    )


@app.get("/borrowings")
def list_borrowings(
    req: Request,
    db: Session = Depends(get_db)
):
    return borrowings_page(req, db)


@app.post("/borrowings")
def borrow_book(
    req: Request,
    book_id: int = Form(...),
    member_id: int = Form(...),
    borrowed_date: date = Form(...),
    db: Session = Depends(get_db),
):
    book = db.get(Book, book_id)
    member = db.get(Member, member_id)

    if not book or not member:
        return borrowings_page(
            req, db, "Please select a valid book and member."
        )

    if book.available < 1:
        return borrowings_page(
            req, db, f"No copies of '{book.title}' are available."
        )

    # Use the date selected by the user
    borrowed_at = datetime.combine(
        borrowed_date,
        datetime.min.time()
    )

    # Calculate due date from borrowing date
    due_at = borrowed_at + timedelta(days=LOAN_DAYS)

    new_borrowing = Borrowing(
        book_id=book.id,
        member_id=member.id,
        borrowed_at=borrowed_at,
        due_at=due_at,
        fine_amount=0,
    )

    db.add(new_borrowing)
    db.commit()

    return go("/borrowings")



@app.post("/borrowings/{borrowing_id}/return")
def return_book(
    borrowing_id: int,
    db: Session = Depends(get_db)
):
    loan = db.get(Borrowing, borrowing_id)

    if loan is None:
        return go("/borrowings")

    if loan.returned_at is not None:
        return go("/borrowings")

    now = datetime.now()

    # Calculate the overdue fine
    fine = calculate_fine(loan.due_at, now)

    # Save return date and fine
    loan.returned_at = now
    loan.fine_amount = fine

    db.commit()

    return go("/borrowings")


@app.post("/borrowings/{borrowing_id}/delete")
def delete_borrowing_history(
    borrowing_id: int,
    db: Session = Depends(get_db)
):
    # Find the borrowing record
    borrowing = db.query(Borrowing).filter(
        Borrowing.id == borrowing_id
    ).first()

    if not borrowing:
        raise HTTPException(
            status_code=404,
            detail="Borrowing record not found"
        )

    # Do not delete active borrowing records
    if borrowing.returned_at is None:
        raise HTTPException(
            status_code=400,
            detail="Return the book before deleting history"
        )

    # Delete the returned history record
    db.delete(borrowing)
    db.commit()

    return RedirectResponse(
        url="/borrowings",
        status_code=303
    )
    
    
    
    
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(
    request: Request,
    db: Session = Depends(get_db)
):

    # 1. Total books
    total_books = db.query(Book).count()

    # 2. Total members
    total_members = db.query(Member).count()

    # 3. Currently issued books
    issued_books = db.query(Borrowing).filter(
        Borrowing.returned_at.is_(None)
    ).count()

    # 4. Returned books
    returned_books = db.query(Borrowing).filter(
        Borrowing.returned_at.isnot(None)
    ).count()

    # 5. Overdue books
    overdue_books = db.query(Borrowing).filter(
        Borrowing.returned_at.is_(None),
        Borrowing.due_at < date.today()
    ).count()

    # 6. Most borrowed books
    top_books = (
        db.query(
            Borrowing.book_id,
            func.count(Borrowing.id).label("borrow_count")
        )
        .group_by(Borrowing.book_id)
        .order_by(func.count(Borrowing.id).desc())
        .limit(5)
        .all()
    )

    # Prepare percentages for CSS bar chart
    max_count = max(
        (item.borrow_count for item in top_books),
        default=1
    )

    top_books_data = [
        {
            "book_id": item.book_id,
            "borrow_count": item.borrow_count,
            "percentage": round(
                item.borrow_count / max_count * 100
            )
        }
        for item in top_books
    ]

    # 7. Recent borrowing activity
    recent_borrowings = (
        db.query(Borrowing)
        .order_by(Borrowing.id.desc())
        .limit(5)
        .all()
    )
    
    generate_notifications(db)
    unread_count = db.query(Notification).filter(
    Notification.is_read == False
    ).count()


    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "total_books": total_books,
            "total_members": total_members,
            "issued_books": issued_books,
            "returned_books": returned_books,
            "overdue_books": overdue_books,
            "top_books": top_books_data,
            "recent_borrowings": recent_borrowings,
            "unread_count": unread_count
        }
    )
    
    
    
def generate_notifications(db: Session):

    today = date.today()
    reminder_date = today + timedelta(days=2)

    borrowings = db.query(Borrowing).filter(
        Borrowing.returned_at.is_(None)
    ).all()

    for borrowing in borrowings:

        if not borrowing.due_at:
            continue

        due_date = borrowing.due_at

        if isinstance(due_date, datetime):
            due_date = due_date.date()

        # OVERDUE BOOK NOTIFICATION
        if due_date < today:

            key = f"borrowing-{borrowing.id}-overdue"

            existing = db.query(Notification).filter(
                Notification.unique_key == key
            ).first()

            if not existing:

                notification = Notification(
                    title="Overdue Book Alert",
                    message=(
                        f"Borrowing #{borrowing.id} "
                        f"has crossed its due date ({due_date})."
                    ),
                    notification_type="overdue",
                    unique_key=key
                )

                db.add(notification)

        # UPCOMING DUE DATE NOTIFICATION
        elif due_date <= reminder_date:

            key = f"borrowing-{borrowing.id}-due-soon"

            existing = db.query(Notification).filter(
                Notification.unique_key == key
            ).first()

            if not existing:

                notification = Notification(
                    title="Book Return Reminder",
                    message=(
                        f"Borrowing #{borrowing.id} "
                        f"is due on {due_date}."
                    ),
                    notification_type="reminder",
                    unique_key=key
                )

                db.add(notification)

    db.commit()




@app.get("/notifications")
def notifications_page(
    request: Request,
    db: Session = Depends(get_db)
):
    generate_notifications(db)

    notifications = db.query(Notification).order_by(
        Notification.created_at.desc()
    ).limit(100).all()

    unread_count = db.query(Notification).filter(
        Notification.is_read == False
    ).count()

    return templates.TemplateResponse(
        request=request,
        name="notifications.html",
        context={
            "notifications": notifications,
            "unread_count": unread_count
        }
    )

@app.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db)
):

    notification = db.query(Notification).filter(
        Notification.id == notification_id
    ).first()

    if notification:
        notification.is_read = True
        db.commit()

    return RedirectResponse(
        url="/notifications",
        status_code=303
    )



@app.post("/notifications/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db)
):

    db.query(Notification).filter(
        Notification.is_read == False
    ).update(
        {"is_read": True},
        synchronize_session=False
    )

    db.commit()

    return RedirectResponse(
        url="/notifications",
        status_code=303
    )
