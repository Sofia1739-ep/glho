import sys, os, pymysql
from PyQt6.QtWidgets import *
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt


def res(p):
    base = getattr(sys, '_MEIPASS', os.path.abspath('.'))
    return os.path.join(base, p)

def get_img(path):
    if not path: return None
    if os.path.exists(path): return path
    p = res(os.path.join('images', os.path.basename(path)))
    return p if os.path.exists(p) else None


class Database:
    def __init__(self):
        try:
            self.conn = pymysql.connect(host='localhost', user='root', password='231326',
                database='shoe_shop2', cursorclass=pymysql.cursors.DictCursor)
            self.cursor = self.conn.cursor()
        except Exception as e:
            QMessageBox.critical(None, 'Ошибка БД', str(e)); sys.exit(1)

    def get_user(self, login, password):
        self.cursor.execute('SELECT u.*, r.name role FROM users u JOIN roles r ON u.role_id=r.id WHERE u.login=%s AND u.password=%s', (login, password))
        return self.cursor.fetchone()

    def get_products(self):
        self.cursor.execute('SELECT * FROM products')
        return self.cursor.fetchall()

    def save_product(self, pid, name, cat, sup, desc, price, qty, disc, img):
        if pid:
            self.cursor.execute('UPDATE products SET name=%s,category=%s,supplier=%s,description=%s,price=%s,quantity=%s,discount=%s,image_path=%s WHERE id=%s',
                (name, cat, sup, desc, price, qty, disc, img, pid))
        else:
            self.cursor.execute('INSERT INTO products(name,category,supplier,description,price,quantity,discount,image_path) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)',
                (name, cat, sup, desc, price, qty, disc, img))
        self.conn.commit()

    def delete_product(self, pid):
        self.cursor.execute('DELETE FROM products WHERE id=%s', (pid,))
        self.conn.commit()


class ProductForm(QDialog):
    def __init__(self, db, parent, p=None):
        super().__init__(parent)
        self.db = db; self.p = p; self.img = p['image_path'] if p else None
        self.setWindowTitle('Редактировать товар' if p else 'Добавить товар')
        layout = QFormLayout(self)
        self.name = QLineEdit(p['name'] if p else '')
        self.category = QLineEdit(p.get('category') or '' if p else '')
        self.supplier = QLineEdit(p.get('supplier') or '' if p else '')
        self.description = QLineEdit(p.get('description') or '' if p else '')
        self.price = QLineEdit(str(p['price']) if p else '')
        self.quantity = QLineEdit(str(p['quantity']) if p else '')
        self.discount = QLineEdit(str(p.get('discount') or 0) if p else '')
        self.lbl_img = QLabel('Не выбрано')
        btn_img = QPushButton('Выбрать фото')
        btn_img.clicked.connect(self.pick_img)
        btn_save = QPushButton('Сохранить')
        btn_save.clicked.connect(self.save)
        for label, widget in [('Название:', self.name), ('Категория:', self.category),
            ('Поставщик:', self.supplier), ('Описание:', self.description),
            ('Цена:', self.price), ('Кол-во:', self.quantity), ('Скидка %:', self.discount),
            ('Фото:', btn_img), ('', self.lbl_img)]:
            layout.addRow(label, widget)
        layout.addRow(btn_save)

    def pick_img(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Фото', '', 'Images (*.png *.jpg *.jpeg)')
        if path: self.img = path; self.lbl_img.setText(os.path.basename(path))

    def save(self):
        price = float(self.price.text() or 0)
        qty = int(self.quantity.text() or 0)
        disc = float(self.discount.text() or 0)
        self.db.save_product(self.p['id'] if self.p else None, self.name.text(),
            self.category.text(), self.supplier.text(), self.description.text(),
            price, qty, disc, self.img)
        self.accept()


class MainWindow(QWidget):
    def __init__(self, db, user):
        super().__init__()
        self.db = db
        self.role = user.get('role', 'guest')
        self.sel_p = None; self.sort_asc = True
        self.setWindowTitle('Магазин Обувь')
        self.resize(900, 640)

        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        top.addWidget(QLabel(f"{user.get('full_name', 'Гость')} [{self.role}]"))
        top.addStretch()
        btn_logout = QPushButton('Выйти')
        btn_logout.clicked.connect(self.logout)
        top.addWidget(btn_logout)
        layout.addLayout(top)

        if self.role == 'admin':
            filter_row = QHBoxLayout()
            self.search = QLineEdit(); self.search.setPlaceholderText('Поиск...')
            self.search.textChanged.connect(self.load_products)
            self.combo_supplier = QComboBox()
            self.combo_supplier.currentIndexChanged.connect(self.load_products)
            self.btn_sort = QPushButton('Кол-во ↑↓')
            self.btn_sort.clicked.connect(self.toggle_sort)
            for w in [self.search, self.combo_supplier, self.btn_sort]:
                filter_row.addWidget(w)
            layout.addLayout(filter_row)

        self.lst = QListWidget()
        self.lst.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        if self.role == 'admin':
            self.lst.itemClicked.connect(lambda i: setattr(self, 'sel_p', i.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.lst)

        if self.role == 'admin':
            btn_row = QHBoxLayout()
            for text, func in [('Добавить', self.add_p), ('Редактировать', self.edit_p), ('Удалить', self.del_p)]:
                btn = QPushButton(text); btn.clicked.connect(func); btn_row.addWidget(btn)
            layout.addLayout(btn_row)

        self.load_products()

    def logout(self):
        self.w = LoginWindow(); self.w.show(); self.close()

    def load_products(self):
        prods = self.db.get_products()
        if self.role == 'admin':
            cur = self.combo_supplier.currentText()
            self.combo_supplier.blockSignals(True)
            self.combo_supplier.clear(); self.combo_supplier.addItem('Все поставщики')
            for s in sorted({p['supplier'] for p in prods if p.get('supplier')}):
                self.combo_supplier.addItem(s)
            self.combo_supplier.setCurrentIndex(max(self.combo_supplier.findText(cur), 0))
            self.combo_supplier.blockSignals(False)
            if self.combo_supplier.currentText() != 'Все поставщики':
                prods = [p for p in prods if p.get('supplier') == self.combo_supplier.currentText()]
            s = self.search.text().lower()
            prods = [p for p in prods if s in (p.get('name','') + p.get('category','') + (p.get('description') or '')).lower()]
        prods.sort(key=lambda p: p['quantity'], reverse=not self.sort_asc)
        self.lst.clear()
        for p in prods:
            card = QFrame(); card.setFixedHeight(130)
            row = QHBoxLayout(card)
            photo = QLabel(); photo.setFixedSize(150, 100)
            img = get_img(p.get('image_path'))
            if img: photo.setPixmap(QPixmap(img).scaled(150, 100, Qt.AspectRatioMode.KeepAspectRatio))
            row.addWidget(photo)
            info = QVBoxLayout()
            disc = float(p.get('discount') or 0)
            price_lbl = QLabel(f"Цена: {p['price']} руб.")
            for t in [f"{p.get('category','')} | {p['name']}", f"Поставщик: {p.get('supplier') or ''}",
                      f"Описание: {p.get('description') or ''}", f"Кол-во: {p['quantity']}"]:
                info.addWidget(QLabel(t))
            info.addWidget(price_lbl)
            row.addLayout(info, stretch=1)
            row.addWidget(QLabel(f'Скидка: {disc}%'))
            item = QListWidgetItem()
            item.setSizeHint(card.sizeHint()); item.setData(Qt.ItemDataRole.UserRole, p)
            self.lst.addItem(item); self.lst.setItemWidget(item, card)

    def toggle_sort(self): self.sort_asc = not self.sort_asc; self.load_products()
    def add_p(self):
        if ProductForm(self.db, self).exec(): self.load_products()
    def edit_p(self):
        if self.sel_p and ProductForm(self.db, self, self.sel_p).exec(): self.load_products()
    def del_p(self):
        if self.sel_p:
            self.db.delete_product(self.sel_p['id']); self.sel_p = None; self.load_products()


class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.db = Database()
        self.setWindowTitle('Вход — Магазин Обувь')
        self.resize(300, 220)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('<h2>Магазин Обувь</h2>'))
        self.login = QLineEdit(); self.login.setPlaceholderText('Логин')
        self.password = QLineEdit(); self.password.setPlaceholderText('Пароль')
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        btn_login = QPushButton('Войти')
        btn_login.clicked.connect(self.auth)
        for w in [self.login, self.password, btn_login]:
            layout.addWidget(w)

    def auth(self):
        user = self.db.get_user(self.login.text(), self.password.text())
        if not user: QMessageBox.warning(self, 'Ошибка', 'Неверный логин или пароль.'); return
        self.open_main(user)

    def open_main(self, user):
        self.w = MainWindow(self.db, user); self.w.show(); self.close()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = LoginWindow()
    window.show()
    sys.exit(app.exec())