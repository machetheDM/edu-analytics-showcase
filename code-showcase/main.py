"""
EduAnalytics — Application Entry Point
=====================================
Run with: python main.py

Shows the PySide6 application bootstrap, high-DPI scaling, and
login → main window signal wiring.
"""
import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt


def main():
    # Enable high-DPI scaling (important for school PCs with varied monitors)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("EduAnalytics")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("EduAnalytics")

    # Ensure DB tables exist and all user accounts are seeded
    # create_database()
    # seed_users()

    # login_window = LoginWindow(auth_fn=authenticate)
    # main_window = MainWindow()
    # main_window.hide()

    # def on_login_success(user):
    #     print(f"[LOGIN] {user.full_name} ({user.role}) signed in")
    #     main_window.set_user(user)
    #     login_window.hide()
    #     main_window.showMaximized()
    
    # def on_logout():
    #     login_window.show()
    #     main_window.hide()
    
    # login_window.login_successful.connect(on_login_success)
    # main_window.logout_requested.connect(on_logout)
    # login_window.show()

    # sys.exit(app.exec())
    print("EduAnalytics entry point — import and call main() to launch")


if __name__ == "__main__":
    main()
