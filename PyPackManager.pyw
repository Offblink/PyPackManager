import sys
import os
import subprocess
import json
import threading
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QLineEdit, QPushButton, QListWidget, QListWidgetItem,
                             QMessageBox, QSplitter, QFrame, QTextEdit, QProgressBar,
                             QFileDialog, QShortcut, QTabWidget, QScrollArea, QGridLayout)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QFont, QIcon, QColor, QTextCursor, QKeySequence

# 设置图标
try:
    self.root.iconbitmap("icon.ico")
except:
    pass

class PackageWorker(QThread):
    """工作线程，用于执行pip命令"""
    finished = pyqtSignal(str, bool, str)  # 任务名, 是否成功, 输出/错误信息
    
    def __init__(self, task_name, command):
        super().__init__()
        self.task_name = task_name
        self.command = command
    
    def run(self):
        try:
            result = subprocess.run(
                self.command,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                shell=True
            )
            
            if result.returncode == 0:
                self.finished.emit(self.task_name, True, result.stdout)
            else:
                self.finished.emit(self.task_name, False, result.stderr or result.stdout)
                
        except Exception as e:
            self.finished.emit(self.task_name, False, str(e))

class PackageManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.packages = {}  # 存储包信息: 包名 -> 版本
        self.init_ui()
        self.load_packages()
        
        # 设置窗口图标
        if os.path.exists('icon.ico'):
            self.setWindowIcon(QIcon('icon.ico'))
    
    def init_ui(self):
        self.setWindowTitle('PyPackManager')
        self.setGeometry(100, 100, 1100, 750)
        
        # 设置窗口图标
        self.setWindowIcon(QIcon.fromTheme('applications-development'))
        
        # 创建标签页部件
        self.tab_widget = QTabWidget()
        self.setCentralWidget(self.tab_widget)
        
        # 创建包管理标签页
        self.create_package_tab()
        
        # 创建使用说明标签页
        self.create_help_tab()
        
        # 设置样式
        self.setStyleSheet(self.get_stylesheet())
    
    def create_package_tab(self):
        """创建包管理标签页"""
        package_tab = QWidget()
        main_layout = QVBoxLayout(package_tab)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # 标题
        title_label = QLabel('PyPackManager')
        title_font = QFont('Arial', 20, QFont.Bold)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet('color: #2c3e50; margin-bottom: 10px;')
        main_layout.addWidget(title_label)
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        
        # 左侧面板 - 已安装的包
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(5)
        
        # 搜索框
        search_frame = QFrame()
        search_layout = QHBoxLayout(search_frame)
        search_layout.setContentsMargins(0, 0, 0, 0)
        
        search_label = QLabel('搜索:')
        search_label.setFixedWidth(40)
        search_layout.addWidget(search_label)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText('输入包名搜索...')
        self.search_input.textChanged.connect(self.filter_packages)
        search_layout.addWidget(self.search_input)
        
        refresh_btn = QPushButton('刷新')
        refresh_btn.clicked.connect(self.load_packages)
        refresh_btn.setFixedWidth(60)
        search_layout.addWidget(refresh_btn)
        
        left_layout.addWidget(search_frame)
        
        # 包列表
        self.package_list = QListWidget()
        self.package_list.setAlternatingRowColors(True)
        self.package_list.setSelectionMode(QListWidget.ExtendedSelection)  # 启用多选
        self.package_list.itemDoubleClicked.connect(self.copy_package_name)
        
        # 添加Delete键快捷键
        delete_shortcut = QShortcut(QKeySequence.Delete, self.package_list)
        delete_shortcut.activated.connect(self.delete_selected_packages)
        
        # 添加Ctrl+A全选快捷键
        select_all_shortcut = QShortcut(QKeySequence("Ctrl+A"), self.package_list)
        select_all_shortcut.activated.connect(self.select_all_packages)
        
        left_layout.addWidget(self.package_list)
        
        # 删除按钮
        delete_btn = QPushButton('删除选中的包')
        delete_btn.clicked.connect(self.delete_selected_packages)
        delete_btn.setFixedHeight(35)
        delete_btn.setObjectName("delete_btn")
        left_layout.addWidget(delete_btn)
        
        # 右侧面板 - 安装新包
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)
        
        # 安装区域
        install_frame = QFrame()
        install_frame.setFrameShape(QFrame.StyledPanel)
        install_layout = QVBoxLayout(install_frame)
        
        install_title = QLabel('安装新包')
        install_title.setFont(QFont('Arial', 12, QFont.Bold))
        install_layout.addWidget(install_title)
        
        # 包名输入
        name_label = QLabel('包名:')
        name_label.setFont(QFont('Arial', 9))
        install_layout.addWidget(name_label)
        
        self.package_input = QLineEdit()
        self.package_input.setPlaceholderText('输入要安装的包名，如: numpy')
        self.package_input.returnPressed.connect(self.install_package)  # 回车安装
        install_layout.addWidget(self.package_input)
        
        # 安装按钮
        self.install_btn = QPushButton('安装')
        self.install_btn.clicked.connect(self.install_package)
        self.install_btn.setFixedHeight(35)
        self.install_btn.setObjectName("install_btn")
        install_layout.addWidget(self.install_btn)
        
        right_layout.addWidget(install_frame)
        
        # 批量操作区域
        batch_frame = QFrame()
        batch_frame.setFrameShape(QFrame.StyledPanel)
        batch_layout = QVBoxLayout(batch_frame)
        
        batch_title = QLabel('批量操作')
        batch_title.setFont(QFont('Arial', 12, QFont.Bold))
        batch_layout.addWidget(batch_title)
        
        # 批量操作按钮
        batch_buttons = [
            ('从requirements.txt安装', self.install_from_file),
            ('导出到requirements.txt', self.export_packages),
            ('清理缓存', self.clean_cache),
        ]
        
        for text, handler in batch_buttons:
            btn = QPushButton(text)
            btn.clicked.connect(handler)
            btn.setFixedHeight(30)
            btn.setObjectName("batch_btn")
            batch_layout.addWidget(btn)
        
        right_layout.addWidget(batch_frame)
        
        # 添加弹性空间
        right_layout.addStretch()
        
        # 状态信息
        status_frame = QFrame()
        status_frame.setFrameShape(QFrame.StyledPanel)
        status_layout = QVBoxLayout(status_frame)
        
        status_title = QLabel('包信息')
        status_title.setFont(QFont('Arial', 12, QFont.Bold))
        status_layout.addWidget(status_title)
        
        self.status_text = QTextEdit()
        self.status_text.setReadOnly(True)
        self.status_text.setMaximumHeight(100)
        self.status_text.setFont(QFont('Courier', 9))
        status_layout.addWidget(self.status_text)
        
        right_layout.addWidget(status_frame)
        
        # 添加左右面板到分割器
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([600, 400])  # 设置初始大小
        
        main_layout.addWidget(splitter)
        
        # 日志区域
        log_frame = QFrame()
        log_frame.setFrameShape(QFrame.StyledPanel)
        log_layout = QVBoxLayout(log_frame)
        
        log_title = QLabel('操作日志')
        log_title.setFont(QFont('Arial', 12, QFont.Bold))
        log_layout.addWidget(log_title)
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont('Courier', 9))
        self.log_text.setMaximumHeight(150)
        log_layout.addWidget(self.log_text)
        
        # 日志按钮
        log_buttons = QHBoxLayout()
        
        clear_log_btn = QPushButton('清空日志')
        clear_log_btn.clicked.connect(self.clear_log)
        clear_log_btn.setFixedHeight(30)
        clear_log_btn.setObjectName("log_btn")
        log_buttons.addWidget(clear_log_btn)
        
        copy_log_btn = QPushButton('复制日志')
        copy_log_btn.clicked.connect(self.copy_log)
        copy_log_btn.setFixedHeight(30)
        copy_log_btn.setObjectName("log_btn")
        log_buttons.addWidget(copy_log_btn)
        
        log_layout.addLayout(log_buttons)
        
        main_layout.addWidget(log_frame)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setMaximumHeight(3)
        self.progress_bar.hide()
        main_layout.addWidget(self.progress_bar)
        
        # 状态栏
        self.status_label = QLabel('就绪')
        self.statusBar().addWidget(self.status_label)
        
        # 连接信号
        self.package_list.itemSelectionChanged.connect(self.update_selection_status)
        
        # 设置删除按钮引用
        self.delete_btn = delete_btn
        
        # 添加包管理标签页
        self.tab_widget.addTab(package_tab, "包管理")
    
    def create_help_tab(self):
        """创建使用说明标签页"""
        help_tab = QWidget()
        help_layout = QVBoxLayout(help_tab)
        help_layout.setContentsMargins(20, 20, 20, 20)
        help_layout.setSpacing(20)
        
        # 标题
        help_title = QLabel('PyPackManager - 使用说明')
        title_font = QFont('Arial', 24, QFont.Bold)
        help_title.setFont(title_font)
        help_title.setAlignment(Qt.AlignCenter)
        help_title.setStyleSheet('color: #2c3e50; margin-bottom: 20px;')
        help_layout.addWidget(help_title)
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        
        # 创建内容部件
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setSpacing(20)
        
        # 功能介绍
        features_frame = QFrame()
        features_frame.setFrameShape(QFrame.StyledPanel)
        features_layout = QVBoxLayout(features_frame)
        
        features_title = QLabel('📋 主要功能')
        features_title.setFont(QFont('Arial', 16, QFont.Bold))
        features_layout.addWidget(features_title)
        
        features_list = [
            "• 查看已安装的Python包及其版本",
            "• 搜索和过滤已安装的包",
            "• 安装新的Python包",
            "• 删除已安装的包（支持多选删除）",
            "• 从requirements.txt文件批量安装包",
            "• 导出当前环境到requirements.txt文件",
            "• 清理pip缓存"
        ]
        
        for feature in features_list:
            feature_label = QLabel(feature)
            feature_label.setFont(QFont('Arial', 11))
            feature_label.setWordWrap(True)
            features_layout.addWidget(feature_label)
        
        content_layout.addWidget(features_frame)
        
        # 基本操作
        operations_frame = QFrame()
        operations_frame.setFrameShape(QFrame.StyledPanel)
        operations_layout = QVBoxLayout(operations_frame)
        
        operations_title = QLabel('🎯 基本操作指南')
        operations_title.setFont(QFont('Arial', 16, QFont.Bold))
        operations_layout.addWidget(operations_title)
        
        operations_grid = QGridLayout()
        operations_grid.setSpacing(15)
        
        operations = [
            ("查看已安装的包", "程序启动时自动加载，或点击'刷新'按钮"),
            ("搜索包", "在搜索框中输入包名关键词实时过滤"),
            ("安装新包", "在右侧输入框输入包名，点击'安装'按钮"),
            ("删除包", "在左侧选中包，点击'删除选中的包'按钮"),
            ("多选操作", "按住Ctrl键多选，或使用Ctrl+A全选"),
            ("批量安装", "点击'从requirements.txt安装'按钮选择文件"),
            ("导出包列表", "点击'导出到requirements.txt'按钮保存"),
            ("清理缓存", "点击'清理缓存'按钮清理pip缓存")
        ]
        
        for i, (operation, description) in enumerate(operations):
            op_label = QLabel(f"🔹 {operation}")
            op_label.setFont(QFont('Arial', 12, QFont.Bold))
            desc_label = QLabel(description)
            desc_label.setFont(QFont('Arial', 10))
            desc_label.setWordWrap(True)
            desc_label.setStyleSheet("color: #555;")
            
            operations_grid.addWidget(op_label, i, 0)
            operations_grid.addWidget(desc_label, i, 1)
        
        operations_layout.addLayout(operations_grid)
        content_layout.addWidget(operations_frame)
        
        # 快捷键
        shortcuts_frame = QFrame()
        shortcuts_frame.setFrameShape(QFrame.StyledPanel)
        shortcuts_layout = QVBoxLayout(shortcuts_frame)
        
        shortcuts_title = QLabel('⌨️ 键盘快捷键')
        shortcuts_title.setFont(QFont('Arial', 16, QFont.Bold))
        shortcuts_layout.addWidget(shortcuts_title)
        
        shortcuts_list = [
            ("Delete", "删除选中的包"),
            ("Ctrl + A", "全选所有包"),
            ("Enter", "在输入框时直接安装包"),
            ("Esc", "清除搜索框内容")
        ]
        
        for shortcut, description in shortcuts_list:
            shortcut_layout = QHBoxLayout()
            
            shortcut_label = QLabel(f"<b>{shortcut}</b>")
            shortcut_label.setFont(QFont('Consolas', 10))
            shortcut_label.setFixedWidth(100)
            
            desc_label = QLabel(description)
            desc_label.setFont(QFont('Arial', 10))
            
            shortcut_layout.addWidget(shortcut_label)
            shortcut_layout.addWidget(desc_label)
            shortcut_layout.addStretch()
            
            shortcuts_layout.addLayout(shortcut_layout)
        
        content_layout.addWidget(shortcuts_frame)
        
        # 常见问题
        faq_frame = QFrame()
        faq_frame.setFrameShape(QFrame.StyledPanel)
        faq_layout = QVBoxLayout(faq_frame)
        
        faq_title = QLabel('❓ 常见问题解答')
        faq_title.setFont(QFont('Arial', 16, QFont.Bold))
        faq_layout.addWidget(faq_title)
        
        faqs = [
            {
                "question": "Q: 为什么有些包删除失败？",
                "answer": "A: 某些包可能是系统必需包或有依赖冲突，需要管理员权限或在虚拟环境中操作。"
            },
            {
                "question": "Q: 安装包时卡住了怎么办？",
                "answer": "A: 检查网络连接，或尝试清理缓存后重新安装。可以使用Ctrl+C中断当前操作。"
            },
            {
                "question": "Q: 如何批量删除包？",
                "answer": "A: 使用Ctrl+点击多选，或使用Ctrl+A全选，然后点击删除按钮。"
            },
            {
                "question": "Q: 为什么包列表为空？",
                "answer": "A: 请检查是否在当前Python环境下运行，或尝试点击'刷新'按钮。"
            }
        ]
        
        for faq in faqs:
            q_label = QLabel(faq["question"])
            q_label.setFont(QFont('Arial', 11, QFont.Bold))
            q_label.setStyleSheet("color: #2c3e50;")
            faq_layout.addWidget(q_label)
            
            a_label = QLabel(faq["answer"])
            a_label.setFont(QFont('Arial', 10))
            a_label.setWordWrap(True)
            a_label.setStyleSheet("color: #555; padding-left: 20px; margin-bottom: 10px;")
            faq_layout.addWidget(a_label)
        
        content_layout.addWidget(faq_frame)
        
        # 注意事项
        notes_frame = QFrame()
        notes_frame.setFrameShape(QFrame.StyledPanel)
        notes_layout = QVBoxLayout(notes_frame)
        
        notes_title = QLabel('⚠️ 注意事项')
        notes_title.setFont(QFont('Arial', 16, QFont.Bold))
        notes_layout.addWidget(notes_title)
        
        notes = [
            "• 删除系统级包可能导致Python环境不稳定，建议在虚拟环境中使用",
            "• 批量操作时请确认选择正确的包，删除操作不可恢复",
            "• 安装包时请确保网络连接正常",
            "• 建议定期清理缓存以节省磁盘空间",
            "• 遇到问题时查看操作日志获取详细信息"
        ]
        
        for note in notes:
            note_label = QLabel(note)
            note_label.setFont(QFont('Arial', 10))
            note_label.setWordWrap(True)
            note_label.setStyleSheet("color: #d35400; padding: 5px;")
            notes_layout.addWidget(note_label)
        
        content_layout.addWidget(notes_frame)
        
        # 添加弹性空间
        content_layout.addStretch()
        
        # 版本信息
        version_label = QLabel('使用PyQt5开发 | 最后更新: 2026年3月19日')
        version_label.setFont(QFont('Arial', 9))
        version_label.setAlignment(Qt.AlignCenter)
        version_label.setStyleSheet("color: #7f8c8d; margin-top: 20px;")
        content_layout.addWidget(version_label)
        
        # 设置滚动区域内容
        scroll_area.setWidget(content_widget)
        help_layout.addWidget(scroll_area)
        
        # 添加快捷键
        esc_shortcut = QShortcut(QKeySequence("Esc"), help_tab)
        esc_shortcut.activated.connect(lambda: self.search_input.clear() if self.tab_widget.currentIndex() == 0 else None)
        
        # 添加使用说明标签页
        self.tab_widget.addTab(help_tab, "使用说明")
        
        # 设置标签页样式
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #ddd;
                border-radius: 4px;
                background-color: white;
            }
            QTabBar::tab {
                background-color: #f8f9fa;
                border: 1px solid #ddd;
                border-bottom: none;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background-color: white;
                border-bottom: 2px solid #3498db;
            }
            QTabBar::tab:hover {
                background-color: #e9ecef;
            }
        """)
    
    def get_stylesheet(self):
        """返回应用程序样式表"""
        return """
            /* 主窗口 */
            QMainWindow {
                background-color: #f5f5f5;
            }
            
            /* 列表 */
            QListWidget {
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: white;
                padding: 2px;
            }
            QListWidget::item {
                padding: 6px;
                border-bottom: 1px solid #f0f0f0;
            }
            QListWidget::item:selected {
                background-color: #3498db;
                color: white;
                border: 1px solid #2980b9;
            }
            QListWidget::item:hover:!selected {
                background-color: #f0f8ff;
            }
            
            /* 输入框 */
            QLineEdit {
                border: 1px solid #ccc;
                border-radius: 4px;
                padding: 6px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 2px solid #3498db;
                padding: 5px;
            }
            QLineEdit[placeholder] {
                color: #999;
            }
            
            /* 文本框 */
            QTextEdit {
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: white;
                font-size: 12px;
            }
            
            /* 框架 */
            QFrame {
                background-color: white;
                border-radius: 6px;
                border: 1px solid #ddd;
            }
            
            /* 按钮通用样式 */
            QPushButton {
                border: none;
                border-radius: 4px;
                font-weight: 500;
                color: #333;
                font-size: 13px;
            }
            
            /* 安装按钮 */
            QPushButton#install_btn {
                background-color: #28a745;
                color: white;
            }
            QPushButton#install_btn:hover {
                background-color: #218838;
            }
            QPushButton#install_btn:disabled {
                background-color: #6c757d;
                color: #ccc;
            }
            QPushButton#install_btn:pressed {
                background-color: #1e7e34;
            }
            
            /* 删除按钮 */
            QPushButton#delete_btn {
                background-color: #dc3545;
                color: white;
            }
            QPushButton#delete_btn:hover {
                background-color: #c82333;
            }
            QPushButton#delete_btn:disabled {
                background-color: #6c757d;
                color: #ccc;
            }
            QPushButton#delete_btn:pressed {
                background-color: #bd2130;
            }
            
            /* 批量操作按钮 */
            QPushButton#batch_btn {
                background-color: #17a2b8;
                color: white;
            }
            QPushButton#batch_btn:hover {
                background-color: #138496;
            }
            QPushButton#batch_btn:pressed {
                background-color: #117a8b;
            }
            
            /* 日志按钮 */
            QPushButton#log_btn {
                background-color: #6c757d;
                color: white;
            }
            QPushButton#log_btn:hover {
                background-color: #5a6268;
            }
            QPushButton#log_btn:pressed {
                background-color: #545b62;
            }
            
            /* 刷新按钮 */
            QPushButton#refresh_btn {
                background-color: #6f42c1;
                color: white;
            }
            QPushButton#refresh_btn:hover {
                background-color: #5e34a6;
            }
            QPushButton#refresh_btn:pressed {
                background-color: #532d95;
            }
            
            /* 标签 */
            QLabel {
                color: #333;
            }
            
            /* 进度条 */
            QProgressBar {
                border: none;
                background-color: #e9ecef;
                border-radius: 2px;
            }
            QProgressBar::chunk {
                background-color: #007bff;
                border-radius: 2px;
            }
            
            /* 标签页样式 */
            QTabWidget::pane {
                border: 1px solid #ddd;
                border-radius: 4px;
                background-color: white;
            }
            QTabBar::tab {
                background-color: #f8f9fa;
                border: 1px solid #ddd;
                border-bottom: none;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background-color: white;
                border-bottom: 2px solid #3498db;
            }
            QTabBar::tab:hover {
                background-color: #e9ecef;
            }
        """
    
    def load_packages(self):
        """加载已安装的包"""
        self.packages.clear()
        self.package_list.clear()
        self.set_ui_enabled(False)
        self.show_progress(True)
        self.status_label.setText('正在加载包列表...')
        
        # 启动工作线程获取包列表
        self.worker = PackageWorker('list', ['pip', 'list', '--format=json'])
        self.worker.finished.connect(self.handle_package_list)
        self.worker.start()
    
    def handle_package_list(self, task_name, success, output):
        """处理包列表结果"""
        self.show_progress(False)
        self.set_ui_enabled(True)
        
        if success:
            try:
                packages = json.loads(output)
                for package in packages:
                    name = package.get('name', '').strip()
                    version = package.get('version', '')
                    
                    if name:  # 确保包名不为空
                        # 去重处理
                        if name.lower() not in self.packages:
                            self.packages[name.lower()] = (name, version)
                
                # 排序并显示
                sorted_packages = sorted(self.packages.values(), key=lambda x: x[0].lower())
                for pkg_name, pkg_version in sorted_packages:
                    item = QListWidgetItem(f'{pkg_name}  ({pkg_version})')
                    item.setData(Qt.UserRole, pkg_name)  # 存储原始包名
                    self.package_list.addItem(item)
                
                self.status_label.setText(f'已加载 {len(self.packages)} 个包')
                self.log_message(f'已加载 {len(self.packages)} 个包')
                
            except json.JSONDecodeError as e:
                self.show_error('解析包列表失败', str(e))
                self.status_label.setText('加载失败')
        else:
            self.show_error('获取包列表失败', output)
            self.status_label.setText('加载失败')
    
    def filter_packages(self):
        """过滤包列表"""
        search_text = self.search_input.text().lower()
        
        for i in range(self.package_list.count()):
            item = self.package_list.item(i)
            package_text = item.text().lower()
            item.setHidden(search_text not in package_text)
        
        # 更新选中状态
        self.update_selection_status()
    
    def delete_selected_packages(self):
        """删除选中的包"""
        selected_items = self.package_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, '警告', '请先选择一个或多个包')
            return
        
        package_names = [item.data(Qt.UserRole) for item in selected_items]
        package_text = '\n'.join([item.text() for item in selected_items])
        
        reply = QMessageBox.question(
            self, '确认删除',
            f'确定要删除以下 {len(package_names)} 个包吗？\n\n{package_text}',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.delete_packages(package_names)
    
    def delete_packages(self, package_names):
        """批量删除包"""
        if not package_names:
            return
        
        self.set_ui_enabled(False)
        self.show_progress(True)
        self.status_label.setText(f'正在删除 {len(package_names)} 个包...')
        
        # 创建删除任务线程
        self.delete_thread = DeleteThread(package_names)
        self.delete_thread.progress.connect(self.on_delete_progress)
        self.delete_thread.finished.connect(self.on_delete_finished)
        self.delete_thread.start()
    
    def on_delete_progress(self, package_name, success, message):
        """删除进度更新"""
        if success:
            self.log_message(f'✓ 已删除: {package_name}')
        else:
            self.log_message(f'✗ 删除失败: {package_name} - {message}')
    
    def on_delete_finished(self):
        """删除完成"""
        self.show_progress(False)
        self.set_ui_enabled(True)
        self.status_label.setText('删除完成')
        
        # 重新加载包列表
        QTimer.singleShot(500, self.load_packages)
    
    def install_package(self):
        """安装新包"""
        package_name = self.package_input.text().strip()
        if not package_name:
            self.show_error('输入错误', '请输入要安装的包名')
            self.package_input.setFocus()
            return
        
        # 检查是否已安装
        if package_name.lower() in self.packages:
            reply = QMessageBox.question(
                self, '已安装',
                f'包 "{package_name}" 已安装。是否重新安装？',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.No:
                return
        
        self.set_ui_enabled(False)
        self.show_progress(True)
        self.status_label.setText(f'正在安装 {package_name}...')
        
        # 启动安装线程
        self.worker = PackageWorker('install', ['pip', 'install', package_name])
        self.worker.finished.connect(lambda success, output: 
                                    self.handle_install_result(package_name, success, output))
        self.worker.start()
    
    def handle_install_result(self, package_name, success, output):
        """处理安装结果"""
        self.show_progress(False)
        self.set_ui_enabled(True)
        
        if success:
            self.status_label.setText(f'安装完成: {package_name}')
            self.log_message(f'✓ 已安装: {package_name}')
            self.package_input.clear()
            
            # 重新加载包列表
            QTimer.singleShot(500, self.load_packages)
        else:
            self.status_label.setText(f'安装失败: {package_name}')
            self.log_message(f'✗ 安装失败: {package_name}')
            
            if 'already satisfied' in output.lower():
                self.show_info('已安装', f'包 "{package_name}" 已是最新版本')
            else:
                self.show_error('安装失败', output)
    
    def install_from_file(self):
        """从requirements.txt文件安装"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, '选择requirements.txt文件',
            '', '文本文件 (*.txt);;所有文件 (*.*)'
        )
        
        if file_path:
            reply = QMessageBox.question(
                self, '确认安装',
                f'是否从文件安装包？\n文件: {file_path}',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes
            )
            
            if reply == QMessageBox.Yes:
                self.set_ui_enabled(False)
                self.show_progress(True)
                self.status_label.setText('正在从文件安装...')
                
                self.worker = PackageWorker('file_install', ['pip', 'install', '-r', file_path])
                self.worker.finished.connect(self.handle_file_install_result)
                self.worker.start()
    
    def handle_file_install_result(self, task_name, success, output):
        """处理文件安装结果"""
        self.show_progress(False)
        self.set_ui_enabled(True)
        
        if success:
            self.status_label.setText('文件安装完成')
            self.log_message('✓ 从文件安装完成')
            
            # 重新加载包列表
            QTimer.singleShot(500, self.load_packages)
        else:
            self.status_label.setText('文件安装失败')
            self.log_message('✗ 文件安装失败')
            self.show_error('安装失败', output)
    
    def export_packages(self):
        """导出包列表到requirements.txt"""
        if not self.packages:
            QMessageBox.warning(self, '警告', '没有可导出的包')
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, '保存requirements.txt',
            'requirements.txt', '文本文件 (*.txt);;所有文件 (*.*)'
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    for pkg_name, pkg_version in sorted(self.packages.values(), key=lambda x: x[0].lower()):
                        f.write(f'{pkg_name}=={pkg_version}\n')
                
                self.log_message(f'✓ 已导出到: {file_path}')
                self.show_info('导出成功', f'已导出 {len(self.packages)} 个包到:\n{file_path}')
                
            except Exception as e:
                self.show_error('导出失败', str(e))
    
    def clean_cache(self):
        """清理pip缓存"""
        reply = QMessageBox.question(
            self, '确认清理',
            '确定要清理pip缓存吗？',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.set_ui_enabled(False)
            self.show_progress(True)
            self.status_label.setText('正在清理缓存...')
            
            self.worker = PackageWorker('clean_cache', ['pip', 'cache', 'purge'])
            self.worker.finished.connect(self.handle_clean_cache_result)
            self.worker.start()
    
    def handle_clean_cache_result(self, task_name, success, output):
        """处理清理缓存结果"""
        self.show_progress(False)
        self.set_ui_enabled(True)
        
        if success:
            self.status_label.setText('缓存清理完成')
            self.log_message('✓ 缓存清理完成')
        else:
            self.status_label.setText('缓存清理失败')
            self.log_message('✗ 缓存清理失败')
            self.log_message(output)
    
    def copy_package_name(self, item):
        """双击复制包名到输入框"""
        package_name = item.data(Qt.UserRole)
        self.package_input.setText(package_name)
        self.package_input.setFocus()
        self.package_input.selectAll()
    
    def select_all_packages(self):
        """全选所有包"""
        self.package_list.selectAll()
    
    def update_selection_status(self):
        """更新选择状态"""
        selected_count = len(self.package_list.selectedItems())
        self.delete_btn.setEnabled(selected_count > 0)
        
        if selected_count > 0:
            self.delete_btn.setText(f'删除选中的包 ({selected_count}个)')
        else:
            self.delete_btn.setText('删除选中的包')
        
        # 显示选中包的信息
        if selected_count == 1:
            item = self.package_list.selectedItems()[0]
            package_name = item.data(Qt.UserRole)
            if package_name.lower() in self.packages:
                pkg_name, pkg_version = self.packages[package_name.lower()]
                self.show_package_info(pkg_name, pkg_version)
        else:
            self.status_text.clear()
    
    def show_package_info(self, package_name, version):
        """显示包信息"""
        self.status_text.clear()
        self.status_text.append(f'包名: {package_name}')
        self.status_text.append(f'版本: {version}')
        self.status_text.append('')
        
        # 获取详细信息的线程
        self.worker = PackageWorker('show', ['pip', 'show', package_name])
        self.worker.finished.connect(self.handle_show_result)
        self.worker.start()
    
    def handle_show_result(self, task_name, success, output):
        """处理包信息结果"""
        if success and output:
            self.status_text.append('详细信息:')
            lines = output.strip().split('\n')
            for line in lines[:10]:  # 只显示前10行
                self.status_text.append(f'  {line}')
    
    def log_message(self, message):
        """记录日志消息"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.log_text.append(f'[{timestamp}] {message}')
        
        # 滚动到底部
        cursor = self.log_text.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.log_text.setTextCursor(cursor)
    
    def clear_log(self):
        """清空日志"""
        self.log_text.clear()
        self.log_message('日志已清空')
    
    def copy_log(self):
        """复制日志到剪贴板"""
        clipboard = QApplication.clipboard()
        clipboard.setText(self.log_text.toPlainText())
        self.log_message('日志已复制到剪贴板')
    
    def set_ui_enabled(self, enabled):
        """设置UI启用状态"""
        self.package_list.setEnabled(enabled)
        self.package_input.setEnabled(enabled)
        self.install_btn.setEnabled(enabled)
        self.delete_btn.setEnabled(enabled and len(self.package_list.selectedItems()) > 0)
        self.search_input.setEnabled(enabled)
        
        # 查找所有批量操作按钮
        for child in self.findChildren(QPushButton):
            if child is not self.install_btn and child is not self.delete_btn:
                if child.text() in ['刷新', '从requirements.txt安装', 
                                   '导出到requirements.txt', '清理缓存',
                                   '清空日志', '复制日志']:
                    child.setEnabled(enabled)
    
    def show_progress(self, show=True):
        """显示/隐藏进度条"""
        if show:
            self.progress_bar.show()
            self.progress_bar.setRange(0, 0)  # 不确定进度
        else:
            self.progress_bar.hide()
    
    def show_error(self, title, message):
        """显示错误对话框"""
        QMessageBox.critical(self, title, str(message)[:500])
        self.log_message(f'✗ {title}: {str(message)[:200]}')
    
    def show_info(self, title, message):
        """显示信息对话框"""
        QMessageBox.information(self, title, message)
        self.log_message(f'ℹ {title}: {str(message)[:200]}')
    
    def closeEvent(self, event):
        """关闭窗口事件"""
        if hasattr(self, 'delete_thread') and self.delete_thread.isRunning():
            self.delete_thread.terminate()
        event.accept()


class DeleteThread(QThread):
    """删除包的线程"""
    progress = pyqtSignal(str, bool, str)  # 包名, 是否成功, 消息
    finished = pyqtSignal()
    
    def __init__(self, package_names):
        super().__init__()
        self.package_names = package_names
    
    def run(self):
        for i, package_name in enumerate(self.package_names, 1):
            try:
                result = subprocess.run(
                    ['pip', 'uninstall', '-y', package_name],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='ignore',
                    shell=True
                )
                
                if result.returncode == 0:
                    self.progress.emit(package_name, True, '成功')
                else:
                    error_msg = result.stderr or result.stdout
                    self.progress.emit(package_name, False, error_msg[:200])
                    
            except Exception as e:
                self.progress.emit(package_name, False, str(e)[:200])
        
        self.finished.emit()


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # 使用Fusion样式，看起来更现代
    
    window = PackageManager()
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()