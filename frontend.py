import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
import subprocess
import os
import json

VM_DIR = os.path.expanduser("~/.simple_qemu_vms")

if not os.path.exists(VM_DIR):
    os.makedirs(VM_DIR)


def has_kvm():
    return os.path.exists("/dev/kvm")


def find_ovmf():
    paths = [
        "/usr/share/OVMF/OVMF_CODE.fd",
        "/usr/share/ovmf/OVMF_CODE.fd"
    ]
    for p in paths:
        if os.path.exists(p):
            return p
    return None


class VMManager(Gtk.Window):
    def __init__(self):
        super().__init__(title="QEMU Manager")
        self.set_default_size(500, 400)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add(box)

        create_btn = Gtk.Button(label="Create a VM")
        create_btn.connect("clicked", self.open_wizard)
        box.pack_start(create_btn, False, False, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.connect("row-activated", self.run_vm)
        box.pack_start(self.listbox, True, True, 0)

        self.refresh_list()

    def refresh_list(self):
        for row in self.listbox.get_children():
            self.listbox.remove(row)

        for vm in os.listdir(VM_DIR):
            vm_path = os.path.join(VM_DIR, vm, "config.json")
            if os.path.exists(vm_path):
                row = Gtk.ListBoxRow()
                row.vm_name = vm
                row.add(Gtk.Label(label=vm))
                self.listbox.add(row)

        self.show_all()

    def open_wizard(self, widget):
        wizard = VMWizard(self)
        wizard.show_all()

    def run_vm(self, listbox, row):
        vm_path = os.path.join(VM_DIR, row.vm_name, "config.json")

        with open(vm_path) as f:
            config = json.load(f)

        cmd = [
            "qemu-system-x86_64",
            "-m", str(config["ram"]),
            "-smp", str(config["cpu"]),
            "-cpu", "host",
            "-drive", f"file={config['disk']},if=virtio"
        ]

        # KVM
        if has_kvm():
            cmd.append("-enable-kvm")

        # BIOS / UEFI
        if config["firmware"] == "uefi":
            ovmf = find_ovmf()
            if ovmf:
                cmd += ["-drive", f"if=pflash,format=raw,readonly=on,file={ovmf}"]

        # ISO
        if config["iso"]:
            cmd += ["-cdrom", config["iso"]]

        # Boot
        cmd += ["-boot", "order=dc"]

        # Network (NAT)
        cmd += [
            "-netdev", "user,id=net0",
            "-device", "virtio-net,netdev=net0"
        ]

        subprocess.Popen(cmd)


class VMWizard(Gtk.Window):
    def __init__(self, manager):
        super().__init__(title="VM Setup Wizard")
        self.manager = manager
        self.set_default_size(400, 350)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add(box)

        self.name = Gtk.Entry()
        self.name.set_placeholder_text("VM Name")
        box.pack_start(self.name, False, False, 0)

        self.iso = Gtk.Entry()
        self.iso.set_placeholder_text("ISO path")
        box.pack_start(self.iso, False, False, 0)

        iso_btn = Gtk.Button(label="Browse ISO")
        iso_btn.connect("clicked", self.browse_iso)
        box.pack_start(iso_btn, False, False, 0)

        self.ram = Gtk.Entry()
        self.ram.set_text("2048")
        box.pack_start(Gtk.Label(label="RAM (MB)"), False, False, 0)
        box.pack_start(self.ram, False, False, 0)

        self.cpu = Gtk.Entry()
        self.cpu.set_text("2")
        box.pack_start(Gtk.Label(label="CPU"), False, False, 0)
        box.pack_start(self.cpu, False, False, 0)

        self.disk = Gtk.Entry()
        self.disk.set_text("20")
        box.pack_start(Gtk.Label(label="Disk (GB)"), False, False, 0)
        box.pack_start(self.disk, False, False, 0)

        # Firmware selection
        self.firmware = Gtk.ComboBoxText()
        self.firmware.append_text("bios")
        self.firmware.append_text("uefi")
        self.firmware.set_active(0)

        box.pack_start(Gtk.Label(label="Firmware"), False, False, 0)
        box.pack_start(self.firmware, False, False, 0)

        create_btn = Gtk.Button(label="Create")
        create_btn.connect("clicked", self.create_vm)
        box.pack_start(create_btn, False, False, 0)

    def browse_iso(self, widget):
        dialog = Gtk.FileChooserDialog(
            title="Select ISO",
            parent=self,
            action=Gtk.FileChooserAction.OPEN
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                           Gtk.STOCK_OPEN, Gtk.ResponseType.OK)

        response = dialog.run()
        if response == Gtk.ResponseType.OK:
            self.iso.set_text(dialog.get_filename())

        dialog.destroy()

    def create_vm(self, widget):
        name = self.name.get_text()
        iso = self.iso.get_text()
        ram = int(self.ram.get_text())
        cpu = int(self.cpu.get_text())
        disk_size = self.disk.get_text()
        firmware = self.firmware.get_active_text()

        vm_path = os.path.join(VM_DIR, name)
        os.makedirs(vm_path, exist_ok=True)

        disk_path = os.path.join(vm_path, "disk.qcow2")

        subprocess.run([
            "qemu-img", "create",
            "-f", "qcow2",
            disk_path,
            f"{disk_size}G"
        ])

        config = {
            "ram": ram,
            "cpu": cpu,
            "disk": disk_path,
            "iso": iso,
            "firmware": firmware
        }

        with open(os.path.join(vm_path, "config.json"), "w") as f:
            json.dump(config, f)

        self.manager.refresh_list()
        self.destroy()


win = VMManager()
win.connect("destroy", Gtk.main_quit)
win.show_all()
Gtk.main()
