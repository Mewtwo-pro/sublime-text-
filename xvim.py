import sublime
import sublime_plugin
import string
import re
import os
import socket
import shutil
import subprocess
import json
myvar = 1  # variable global
current_path = "."
buscar_mode = 1
viewport = None
sub_char = 0
select_mode = 0
context_input = "git init"
palabra_buscar = "def"
char_abajo = "a"
char_arriba = "a"
saved_line = 1

startLinesel= 1
endLinesel = 2

class StartWordSelectorCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        view = self.view
        
        # 1. Obtener la línea actual antes de modificar el buffer
        current_sel = view.sel()[0]
        original_line_region = view.line(current_sel)
        original_line_text = view.substr(original_line_region)
        line_start = original_line_region.a

        # 2. Algoritmo de detección por tipo de carácter
        word_data = [] 
        prev_type = None

        for col_idx, ch in enumerate(original_line_text):
            if ch.isspace():
                current_type = "space"
            elif ch.isalnum() or ch == '_':
                current_type = "word"
            else:
                current_type = "symbol"

            if current_type != "space":
                if prev_type is None or prev_type == "space" or prev_type != current_type:
                    buffer_point = line_start + col_idx
                    _, visual_col = view.rowcol(buffer_point)
                    word_data.append((visual_col, buffer_point))

            prev_type = current_type

        if not word_data:
            print("No se encontraron elementos válidos en la línea actual.")
            return

        labels = ["a", "s", "d", "f", "g", "h", "j", "k", "l", "q", "w", "e", "r", "u", "i", "o", "p"]
        
        # 3. Crear la línea temporal vacía
        view.insert(edit, line_start, "\n")
        placeholder_region = sublime.Region(line_start, line_start + 1)
        

        # 4. Construir el HTML plano libre de estilos que alteren el ancho métrico
        phantom_set = sublime.PhantomSet(view, "indent_labels")
        mapping = {}

        html_body = ""
        last_visual_col = 0

        for i, (visual_col, original_buffer_point) in enumerate(word_data):
            if i >= len(labels):
                break
            
            label = labels[i]
            mapping[label] = original_buffer_point

            spaces_needed = visual_col - last_visual_col
            if spaces_needed > 0:
                html_body += "&nbsp;" * spaces_needed

            html_body += f"<span style='color: #707070; background-color: #bb9fd4;'>{label}</span>"
            last_visual_col = visual_col + 1

        html_content = f"""
            <div style="
                font-family: inherit; 
                white-space: pre; 
                line-height: 1em;
                margin: 0px; 
                padding: 0px;
            ">{html_body}</div>
        """

        phantoms = [sublime.Phantom(
            sublime.Region(line_start, line_start),
            html_content,
            sublime.LAYOUT_INLINE
        )]
        phantom_set.update(phantoms)

        # 5. Abrir el Input Panel
        view.window().show_input_panel(
            "Selecciona posición:",
            "",
            None, # Ya no necesitamos on_done (Enter) obligatoriamente
            lambda text: self.on_change(view, phantom_set, placeholder_region, text, mapping),
            lambda: self.on_cancel(view, phantom_set, placeholder_region)
        )

    def on_change(self, view, phantom_set, placeholder_region, text, mapping):
        global myvar
        if len(text) >= 1:
            key = text[0].lower() # Tomamos únicamente la primera letra escrita
            
            # Cierre seguro: Ocultamos el panel de inmediato para congelar el foco en la vista principal
            view.window().run_command("hide_panel", {"cancel": True})
            
            # Limpiamos los phantoms y la línea temporal
            self.clean_up(view, phantom_set, placeholder_region)

            # Si la tecla mapea a una palabra, movemos el cursor al punto exacto
            if key in mapping:
                target_point = mapping[key]
                view.sel().clear()
                view.sel().add(sublime.Region(target_point, target_point))
                view.show(target_point)
                sublime.set_timeout(lambda: self.view.run_command("undo"), 0)
                myvar = 1

    def on_cancel(self, view, phantom_set, placeholder_region):
        self.clean_up(view, phantom_set, placeholder_region)

    def clean_up(self, view, phantom_set, placeholder_region):
        phantom_set.update([])
        view.run_command("start_word_erase_region", {
            "a": placeholder_region.a,
            "b": placeholder_region.b
        })


class StartWordEraseRegionCommand(sublime_plugin.TextCommand):
    def run(self, edit, a, b):
        self.view.erase(edit, sublime.Region(a, b))
class CmdTerminusCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar, viewport
        window = self.view.window()
        viewport = self.view.window().active_view()
        myvar = 2
        if not window:
            return
        # 2. Obtener la ruta del archivo actual de forma segura
        view = window.active_view()
        if view and view.file_name():
            start_dir = os.path.dirname(view.file_name())
        else:
            # Si el archivo no está guardado, usa la carpeta del proyecto 
            # o el directorio raíz del usuario
            folders = window.folders()
            start_dir = folders[0] if folders else os.path.expanduser("~")

        print(f"[CmdTerminus] Ejecutando en: {start_dir}")
        self.view.window().run_command(
            "terminus_open",
            {
                "panel_name": "Terminus",
                "cwd": start_dir
            }
        )
        comando_remote= """
        g++ animbody.cpp -o programa -lsfml-graphics -lsfml-window -lsfml-system > salida.txt 2>&1

        if [ $? -eq 0 ]; then
            ./programa
        else
            echo "---------  ERROR en salida.txt --------------"
        fi
        """        
        sublime.set_timeout(lambda: window.run_command(
            "terminus_send_string",
            {
                "string": f"{comando_remote}\n"
            }
        ), 300) # Subí a 300ms porque 100ms a veces se queda corto si la PC va lenta
        
        update_status(self.view)        
class SublimePinPickerCommand(sublime_plugin.WindowCommand):
    def run(self):
        # 1. Guardamos la vista (archivo) actual
        self.target_view = self.window.active_view()
        if not self.target_view:
            return

        # Obtenemos todo el texto del archivo actual
        entire_region = sublime.Region(0, self.target_view.size())
        content = self.target_view.substr(entire_region)
        lines = content.splitlines()

        self.items = []
        # Regex para buscar tanto '// PIN:' como '# PIN:'
        pin_regex = re.compile(r'(?://|#)\s*PIN:\s*(.+)$')

        for idx, line in enumerate(lines):
            match = pin_regex.search(line)
            if match:
                lnum = idx + 1  # Base 1 para el usuario
                comment_text = match.group(1).strip()
                
                self.items.append({
                    "text": f"{lnum}: {comment_text}",
                    "line": lnum
                })

        if not self.items:
            sublime.status_message("No se encontraron comentarios PIN")
            return

        # Preparamos la lista para el Quick Panel
        panel_options = [item["text"] for item in self.items]

        # 2. Mostramos el Quick Panel (SIN on_highlight)
        self.window.show_quick_panel(
            items=panel_options,
            on_select=self.on_select
        )

    def on_select(self, index):
        # Si el usuario cancela con Esc, index es -1 y no hace nada
        global myvar
        if index == -1:
            return
        
        # 3. Solo se ejecuta al presionar ENTER
        chosen_item = self.items[index]
        line_to_go = chosen_item["line"]

        # Volvemos a enfocar el archivo
        self.window.focus_view(self.target_view)

        # Convertimos número de línea a la posición real en el buffer (text point)
        text_point = self.target_view.text_point(line_to_go - 1, 0)
        
        # Movemos el cursor y limpiamos selecciones previas
        self.target_view.sel().clear()
        self.target_view.sel().add(sublime.Region(text_point, text_point))
        
        # Centramos la pantalla en la línea elegida (equivalente a zz)
        self.target_view.show_at_center(text_point)
        myvar = 1
class PrintSelectionLinesCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global startLinesel, endLinesel
        
        hay_seleccion = False
        
        for region in self.view.sel():
            if not region.empty():
                hay_seleccion = True
                startLinesel = self.view.rowcol(region.begin())[0] + 1
                endLinesel = self.view.rowcol(region.end())[0] + 1
                print(f"Selección -> Inicio: Línea {startLinesel} | Fin: Línea {endLinesel}")
        
        if not hay_seleccion:
            print("No hay ninguna selección activa.")

class IndentSelectorCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        view = self.view
        
        # 1. Crear una línea temporal justo arriba del cursor
        current_sel = view.sel()[0]
        line_start = view.line(current_sel).a
        view.insert(edit, line_start, "\n")
        
        # Guardamos la región exacta de la nueva línea en blanco (incluyendo su salto de línea)
        placeholder_region = sublime.Region(line_start, line_start + 1)

        # 2. Renderizar los Phantoms horizontalmente en esa nueva línea
        phantom_set = sublime.PhantomSet(view, "indent_labels")
        labels = ["a", "s", "d", "f", "g", "h", "j", "k", "l"]
        
        html_content = "<span style='font-family: monospace; white-space: pre; color: #50fa7b; font-weight: bold;'>"
        for label in labels:
            html_content += f"{label}   "  # Letra + 3 espacios para simular bloques de 4
        html_content += "</span>"

        phantoms = [sublime.Phantom(
            sublime.Region(line_start, line_start),
            html_content,
            sublime.LAYOUT_INLINE
        )]
        phantom_set.update(phantoms)
        self.phantom_set = phantom_set
        self.placeholder_region = placeholder_region
        # 3. Abrir el Input Panel en la parte inferior de Sublime Text
        # Pasamos las referencias de limpieza a las funciones callback
        view.window().show_input_panel(
            "Elige nivel de indentación (a, s, d...):", # Etiqueta del input
            "",                                         # Texto inicial vacío
            lambda text: self.on_done(view, phantom_set, placeholder_region, text),
            self.on_change,
            lambda: self.on_cancel(view, phantom_set, placeholder_region)
        )

    def on_change(self, text):
        global startLinesel , endLinesel
        if " " in text:
            self.view.window().run_command("hide_panel", {"cancel": True})            
            self.view.window().run_command("print_selection_lines")
            self.on_done(self.view ,startLinesel ,endLinesel,self.phantom_set , self.placeholder_region , text)
    def on_done(self, view,start ,end, phantom_set, placeholder_region, text):
        # Al presionar ENTER, procesamos la entrada
        global myvar, select_mode
        labels = ["a", "s", "d", "f", "g", "h", "j", "k", "l"]
        key = text.strip().lower()

        # Primero limpiamos la interfaz (phantoms y línea temporal)
        self.clean_up(view, phantom_set, placeholder_region)

        # Si la letra es válida, insertamos los espacios correspondientes
        if key in labels:
            level = labels.index(key)
            spaces = level * 4
            view.run_command("jump_columns_adjust", {
                "start_row": start - 2,
                "end_row": end - 2,
                "target_col": spaces
            })
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            sublime.set_timeout(lambda: self.view.run_command("undo"), 0)
            myvar = 1
            select_mode = 0


    def on_cancel(self, view, phantom_set, placeholder_region):
        # Si el usuario pulsa ESC o cancela, simplemente limpiamos sin insertar nada
        self.clean_up(view, phantom_set, placeholder_region)

    def clean_up(self, view, phantom_set, placeholder_region):
        # Eliminar los phantoms de la pantalla
        phantom_set.update([])
        # Borrar la línea temporal arriba del cursor usando un comando secundario
        view.run_command("indent_selector_erase_region", {
            "a": placeholder_region.a,
            "b": placeholder_region.b
        })


# --- COMANDOS AUXILIARES SEGUROS PARA MUTAR TEXTO ---

class IndentSelectorInsertTextCommand(sublime_plugin.TextCommand):
    def run(self, edit, text):
        # Inserta los espacios en la posición actual del cursor
        for region in self.view.sel():
            self.view.insert(edit, region.b, text)


class IndentSelectorEraseRegionCommand(sublime_plugin.TextCommand):
    def run(self, edit, a, b):
        # Borra de forma segura la línea temporal creada originalmente
        self.view.erase(edit, sublime.Region(a, b))

LABELS = ["a", "s", "d", "f", "g", "h", "j", "k", "l"]
PHANTOM_KEY = "jump_columns"


class JumpColumnsAdjustCommand(sublime_plugin.TextCommand):
    def run(self, edit, start_row, end_row, target_col):
        view = self.view

        first_line = view.line(view.text_point(start_row, 0))
        first_text = view.substr(first_line)

        current_indent = len(first_text) - len(first_text.lstrip(" "))
        diff = target_col - current_indent

        for row in range(end_row, start_row - 1, -1):
            line = view.line(view.text_point(row, 0))
            text = view.substr(line)

            if not text.strip():
                continue

            if diff > 0:
                view.insert(edit, line.begin(), " " * diff)

            elif diff < 0:
                indent = len(text) - len(text.lstrip(" "))
                remove = min(abs(diff), indent)

                view.erase(
                    edit,
                    sublime.Region(line.begin(), line.begin() + remove)
                )

        start = view.text_point(start_row, 0)
        end = view.line(view.text_point(end_row, 0)).end()

        view.sel().clear()
        view.sel().add(sublime.Region(start, end))

        self.cleanup(view)

    def cleanup(self, view):
        sublime.PhantomSet(view, PHANTOM_KEY).update([])

        view.settings().erase("jump_columns_active")
        view.settings().erase("jump_columns_start")
        view.settings().erase("jump_columns_end")
        view.settings().erase("jump_columns_phantom")


class JumpColumnsListener(sublime_plugin.EventListener):

    def on_text_command(self, view, command_name, args):

        if not view.settings().get("jump_columns_active"):
            return None

        if command_name == "insert" and args and "characters" in args:

            key = args["characters"]

            if key in LABELS:

                idx = LABELS.index(key)

                view.run_command(
                    "jump_columns_adjust",
                    {
                        "start_row": view.settings().get("jump_columns_start"),
                        "end_row": view.settings().get("jump_columns_end"),
                        "target_col": idx * 4,
                    },
                )

            else:
                sublime.PhantomSet(view, PHANTOM_KEY).update([])
                view.settings().erase("jump_columns_active")

            return ("noop", {})

        if command_name != "insert":
            sublime.PhantomSet(view, PHANTOM_KEY).update([])
            view.settings().erase("jump_columns_active")
            return ("noop", {})

        return None
    
class MiniExplorerCommand(sublime_plugin.WindowCommand):

    def run(self):
        view = self.window.active_view()

        if view and view.file_name():
            start_dir = os.path.dirname(
                view.file_name()
            )
        else:
            start_dir = os.path.expanduser("~")
        self.open_folder(start_dir)

    def open_folder(
        self,
        folder,
        select_last=False
    ):

        self.current_folder = folder

        items = []

        # Retroceder
        if os.path.dirname(folder) != folder:
            items.append("..")

        # Seleccionar último elemento
        items.append("/.")

        for name in sorted(os.listdir(folder)):
            items.append(name)

        selected_index = 0

        if select_last and len(items) > 0:
            selected_index = len(items) - 1

        self.window.show_quick_panel(
            items,
            lambda index: self.on_done(index, items),
            selected_index=selected_index
        )
    def edit_run(self, path):
        global current_path
        current_path = path
        self.opciones = [
            [f"> {path}", "ruta_work"],
            ["nuevoFile", "crear_elemento_en_carpeta"],
            ["github", "github"],
            ["gitDataJson", "git_json_data"],
            ["eliminarFile", "eliminar_elemento_lista"]
        ]
        self.window.show_quick_panel([opc[0] for opc in self.opciones], self.on_select)

    def on_select(self, indice):
        if indice != -1: 
            comando = self.opciones[indice][1]
            if comando != "ruta_work" :
                self.window.run_command(comando)
                self.window.active_view().run_command(comando)
        
    def on_done(
        self,
        index,
        items
    ):
        global current_path,char_abajo
        if index == -1:
            return

        selected = items[index]

        # Subir un nivel
        if selected == "..":
            current_path = os.path.dirname(self.current_folder)
            self.open_folder(
                current_path
            )
            return

        # Seleccionar el último elemento
        if selected == "/.":
            self.edit_run(
                self.current_folder
            )
            return

        fullpath = os.path.join(
            self.current_folder,
            selected
        )
        
        if char_abajo == "navegar" :
            if os.path.isdir(fullpath):
                self.open_folder(fullpath)
            else:
                self.window.open_file(fullpath)
        elif char_abajo == "eliminarFile":
            if os.path.isdir(
                fullpath
            ):
                shutil.rmtree(
                    fullpath
                )
            else:

                os.remove(
                    fullpath
                )
class SaveLinePositionCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global saved_line
        cursor = self.view.sel()[0].begin()
        saved_line = self.view.rowcol(cursor)[0]
        sublime.status_message(f"Línea {saved_line + 1} guardada.")

class SelectToSavedLineCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global saved_line
        if saved_line is None:
            sublime.error_message("Primero debes guardar una línea.")
            return

        # Obtener la línea actual
        cursor = self.view.sel()[0].begin()
        current_line = self.view.rowcol(cursor)[0]
        
        # Determinar el rango de líneas
        start = min(saved_line, current_line)
        end = max(saved_line, current_line)
        
        # Convertir a regiones de texto
        start_pt = self.view.text_point(start, 0)
        end_pt = self.view.line(self.view.text_point(end, 0)).end()
        
        # Seleccionar el bloque
        self.view.sel().clear()
        self.view.sel().add(sublime.Region(start_pt, end_pt))

class SeleccionarPorLetrasCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        self.view.window().show_input_panel(
            "Ingrese dos letras:",
            "",
            self.on_done,
            self.ostart_word_selectorn_change,
            None
        )
    def on_change(self, text):
        if " " in text:
            self.on_done(text)
            self.view.window().run_command("hide_panel", {"cancel": True})            
    def on_done(self, texto):
        global char_abajo, char_arriba

        if len(texto) < 2:
            sublime.status_message(
                "Debe ingresar al menos dos letras"
            )
            return

        # guardar letras
        char_arriba = texto[0]
        char_abajo = texto[1]

        self.seleccionar_rango()

    def seleccionar_rango(self):
        global char_arriba, char_abajo, myvar, select_mode
        
        view = self.view
        cursor = view.sel()[0].begin()

        contenido = view.substr(
            sublime.Region(0, view.size())
        )

        # buscar hacia atrás
        pos_inicio = contenido.rfind(
            char_arriba,
            0,
            cursor
        )

        if pos_inicio == -1:
            sublime.status_message(
                f"No se encontró '{char_arriba}' hacia atrás"
            )
            return

        pos_inicio += 1

        # buscar hacia adelante
        pos_fin = contenido.find(
            char_abajo,
            cursor
        )

        if pos_fin == -1:
            sublime.status_message(
                f"No se encontró '{char_abajo}' hacia adelante"
            )
            return

        view.sel().clear()
        view.sel().add(
            sublime.Region(
                pos_inicio,
                pos_fin
            )
        )

        view.show(pos_fin)
        myvar = 2
        select_mode= 1
        update_status(self.view)        
        
class GithubCommand(sublime_plugin.TextCommand):
    def run(self,edit):
        global current_path

        entrada = "git_data.json"
        self.ruta_base = current_path
        self.ruta_final = os.path.join(
            self.ruta_base,
            entrada
        )
        self.previous_view = self.view.window().active_view()
        self.view.window().run_command(
            "terminus_open",
            {
                "panel_name": "Terminus",
                "cwd": self.ruta_base
            }
        )
        sublime.set_timeout(lambda: self.enviar(), 500)

    def enviar(self):
        global myvar
        global context_input
        if not os.path.exists(self.ruta_final):
            sublime.status_message("no existe GIT_DATA")
            return        
        if context_input == "git init":
            self.view.window().run_command(
                "terminus_send_string",
                {
                    "string": f"git init \n"
                }
            )            
            context_input = "git_remote"
            self.back_fucus()
        elif context_input == "git_remote" : 
            with open(self.ruta_final, "r", encoding="utf-8") as archivo:
                datos= json.load(archivo)
                url = datos.get("url_push")
                comando_remote = f"git remote add origin {url}"
            self.view.window().run_command(
                "terminus_send_string",
                {
                    "string": f"{comando_remote} \n"
                }
            )            
            context_input = "git_branch"
            self.back_fucus()
        elif context_input == "git_branch":
            myvar = 0
            self.view.window().show_input_panel(
                "name RAMA :",
                "",
                self.on_done,
                self.on_change,
                None
            )
        elif context_input == "git_add":
            with open(self.ruta_final, "r", encoding="utf-8") as archivo:
                datos= json.load(archivo)
                files_add = datos.get("files_path")
            for i in files_add:
                comando_remote = f"git add {i}"
                self.view.window().run_command(
                    "terminus_send_string",
                    {
                        "string": f"{comando_remote} \n"
                    }
                )            
            context_input = "git_commit"
            self.back_fucus()
        elif context_input == "git_commit":
            comando_remote = f"git commit -m \"{self.name_rama}\""
            self.view.window().run_command(
                "terminus_send_string",
                {
                    "string": f"{comando_remote} \n"
                }
            )            
            context_input = "git_push"
            self.back_fucus()                     
        elif context_input == "git_push":
            comando_remote = f"git push -u origin {self.name_rama}"
            self.view.window().run_command(
                "terminus_send_string",
                {
                    "string": f"{comando_remote} \n"
                }
            )            
            context_input = "git_final"
            self.back_fucus()
        elif context_input == "git_final":
            ruta_git = os.path.join(self.ruta_base, '.git')
            if os.path.exists(ruta_git):
                try :
                    shutil.rmtree(ruta_git)
                except Exception as e:                    
                    sublime.status_message(f"error : {e}")
            else: 
                sublime.status_message("la carpeta .git no existe")
            self.view.window().run_command(
                "terminus_send_string",
                {
                    "string": f"echo proceso-terminado-bye \n"
                }
            )            
            context_input = "git init"
            self.back_fucus()                                 
        else : 
            context_input = "git init"
            self.back_fucus()
    def back_fucus(self):
        global myvar
        if self.previous_view:
            sublime.set_timeout(
                lambda:self.view.window().focus_view(self.previous_view),100
            )
            myvar = 1
            update_status(self.view)        
            return
    def switch_rama(self , name_rama):
        global context_input
        self.name_rama = name_rama
        self.view.window().run_command(
            "terminus_send_string",
            {
                "string": f"git checkout -b {name_rama} \n"
            }
        )            
        context_input = "git_add"
        self.back_fucus()        
    def on_change(self, text):
        if " " in text:
            self.on_done(text)
            self.view.window().run_command("hide_panel", {"cancel": True})            
    def on_done(self, entrada):
        entrada = entrada.strip()
        self.view.window().run_command(
            "terminus_open",
            {
                "panel_name": "Terminus",
                "cwd": self.ruta_base
            }
        )
        sublime.set_timeout(lambda: self.switch_rama(entrada), 500)
class MoveOrCloneToBottomCommand(sublime_plugin.WindowCommand):
    def run(self):
        window = self.window
        current_view = window.active_view()

        if not current_view or not current_view.file_name():
            return

        file_path = current_view.file_name()
        target_group = 1

        # Crear layout de dos paneles verticales si no existe
        if window.num_groups() == 1:
            window.run_command("set_layout", {
                "cols": [0.0, 1.0],
                "rows": [0.0, 0.5, 1.0],
                "cells": [
                    [0, 0, 1, 1], # arriba
                    [0, 1, 1, 2]  # abajo
                ]
            })

        # Buscar si ya existe una copia en otro grupo
        for group_index in range(window.num_groups()):
            if group_index == target_group:
                continue

            for v in window.views_in_group(group_index):
                if v != current_view and v.file_name() == file_path:
                    window.set_view_index(v, target_group, 0)
                    window.focus_view(v)
                    return

        # Guardar vistas antes del clon
        before = set(window.views())

        # Crear clon
        window.run_command("clone_file")

        # Encontrar la nueva vista creada
        after = set(window.views())
        new_views = after - before

        if new_views:
            new_view = new_views.pop()

            window.set_view_index(
                new_view,
                target_group,
                len(window.views_in_group(target_group))
            )

            window.focus_view(new_view)
class OpenTerminalBufferCommand(sublime_plugin.WindowCommand):
    """Atajo 1: Abre un buffer temporal limpio"""
    def run(self):
        view = self.window.new_file()
        view.set_name("Terminal Buffer")
        view.set_scratch(True) # Para que no pida guardar al cerrar
        view.settings().set("word_wrap", True)
        view.run_command("append", {"characters": "# Escribe tu comando abajo y presiona el atajo para enviar:\n\n"})

class SendTerminalCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        all_text = self.view.substr(sublime.Region(0, self.view.size()))
        lines = all_text.splitlines()
        last_command = ""
        for line in reversed(lines):
            if line.strip() and not line.startswith("#") and not line.startswith("[Error"):
                last_command = line.strip()
                break
        if not last_command:
            sublime.status_message("No se encontró ningún comando válido.")
            return
        
        fifo_path = "/tmp/mi_terminal_fifo"
        try:
            with open(fifo_path, 'w') as fifo:
                fifo.write(last_command + '\n')
        except Exception as e:
            print(f"Error al enviar: {e}")
        
        # Mover el cursor al final de todo para el siguiente comando
        self.view.sel().clear()
        self.view.sel().add(sublime.Region(self.view.size(), self.view.size()))

class FindOpenTabsCommand(sublime_plugin.WindowCommand):
    def run(self):
        # Obtener todas las pestañas (views) de la ventana actual
        views = self.window.views()
        
        if not views:
            sublime.status_message("No hay pestañas abiertas.")
            return

        items = []
        valid_views = []

        for view in views:
            # Si el archivo está guardado, obtenemos su nombre y ruta
            if view.file_name():
                name = os.path.basename(view.file_name())
                folder = os.path.dirname(view.file_name())
            else:
                # Si es un archivo nuevo sin guardar (Untitled)
                name = view.name() if view.name() else "Untitled"
                folder = "Archivo no guardado"

            # Si la pestaña está modificada (tiene cambios sin guardar), le añadimos un indicador
            if view.is_dirty():
                name = f"● {name}"

            # Guardamos la vista para poder referenciarla luego
            valid_views.append(view)
            
            # Fo\rmateamos el elemento para el buscador
            items.append(sublime.QuickPanelItem(
                trigger=name,
                details=folder,
                annotation="Pestaña Abierta"
            ))

        def on_done(index):
            if index == -1:
                return  # El usuario canceló con Esc
            
            # Llevar al usuario a la pestaña seleccionada
            target_view = valid_views[index]
            self.window.focus_view(target_view)

        # Mostrar el panel de búsqueda
        self.window.show_quick_panel(items, on_done)
        
        
class FindRecentFilesCommand(sublime_plugin.WindowCommand):
    def run(self):
        # Obtener la lista de archivos abiertos recientemente desde la configuración global
        settings = sublime.load_settings("Session.sublime-session")
        
        # Intentamos leer de la sesión actual o de la última guardada
        recent_files = settings.get("recent_files", [])
        
        if not recent_files:
            # Alternativa si la sesión principal no los tiene cargados en ese formato
            # Sublime guarda un historial por cada ventana en su base de datos interna
            sublime.status_message("No se encontraron archivos recientes en la sesión.")
            # Intentamos usar la API directa si está disponible en versiones recientes
            recent_files = self.window.file_history() if hasattr(self.window, "file_history") else []

        if not recent_files:
            sublime.error_message("No hay archivos recientes registrados.")
            return

        # Limpiar la lista (eliminar duplicados y asegurar que existan caminos válidos)
        items = []
        for f in recent_files:
            # Formateamos para que se vea el nombre del archivo arriba y la ruta abajo
            name = os.path.basename(f)
            folder = os.path.dirname(f)
            items.append(sublime.QuickPanelItem(
                trigger=name,
                details=folder,
                annotation="Reciente"
            ))

        def on_done(index):
            if index == -1:
                return  # El usuario canceló (presionó Esc)
            
            # Abrir el archivo seleccionado
            selected_file = recent_files[index]
            self.window.open_file(selected_file)

        # Mostrar el buscador (Quick Panel)
        self.window.show_quick_panel(items, on_done)
def update_status(view):
    """Actualiza la barra de estado permanentemente."""
    if view:
        view.set_status("myvar_status", f"MODE = {myvar}")
class RenombrarElementoListaCommand(sublime_plugin.TextCommand):

    def run(self, edit):

        if self.view.name() != "Lista de Archivos":
            return

        linea = self.view.line(
            self.view.sel()[0]
        )

        texto = self.view.substr(
            linea
        ).strip()

        if (
            texto.startswith("Archivos en:")
            or texto.startswith("=")
            or texto == ""
        ):
            return

        self.nombre_original = texto
        self.es_carpeta = texto.endswith("/")

        carpeta_actual = self.view.settings().get(
            "explorer_path"
        )

        self.ruta_original = os.path.join(
            carpeta_actual,
            texto.rstrip("/")
        )

        nombre_input = texto.rstrip("/")

        self.view.window().show_input_panel(
            "Nuevo nombre:",
            nombre_input,
            self.on_done,
            None,
            None
        )

    def on_done(self, nuevo_nombre):

        nuevo_nombre = nuevo_nombre.strip()

        if not nuevo_nombre:
            return

        carpeta_actual = self.view.settings().get(
            "explorer_path"
        )

        nueva_ruta = os.path.join(
            carpeta_actual,
            nuevo_nombre
        )

        try:

            os.rename(
                self.ruta_original,
                nueva_ruta
            )

            self.view.run_command(
                "refrescar_lista_archivos"
            )

        except Exception as e:

            sublime.error_message(str(e))
class EliminarElementoListaCommand(sublime_plugin.TextCommand):

    def run(self, edit):
        global char_abajo
        char_abajo = "eliminarFile"
        myvar = 0
        self.view.window().run_command("mini_explorer")


class RefrescarListaArchivosCommand(sublime_plugin.TextCommand):

    def run(self, edit):

        carpeta = self.view.settings().get(
            "explorer_path"
        )

        if not carpeta:
            return

        try:
            contenido = generar_contenido(carpeta)

        except Exception as e:
            sublime.error_message(str(e))
            return

        self.view.set_read_only(False)

        region_total = sublime.Region(
            0,
            self.view.size()
        )

        self.view.replace(
            edit,
            region_total,
            contenido
        )

        self.view.set_read_only(True)

class GitJsonDataCommand(sublime_plugin.TextCommand):

    def run(self, edit):
        global current_path
        self.ruta_base = current_path
        entrada = "git_data.json"
        ruta_final = os.path.join(
            self.ruta_base,
            entrada
        )
        try:
            if os.path.exists(ruta_final):
                sublime.status_message("ya existe GIT_DATA")
                return
                
            datos = {
                "files_path": [],
                "url_push": "manuel.git",
            }
            with open(ruta_final, "w", encoding="utf-8") as archivo:
                json.dump(datos, archivo, indent=4, ensure_ascii=False)

            self.view.window().open_file(
                ruta_final
            )
            self.view.run_command(
                "refrescar_lista_archivos"
            )

        except Exception as e:

            sublime.error_message(
                f"Error: {e}"
            )
     

class CrearElementoEnCarpetaCommand(sublime_plugin.TextCommand):

    def run(self, edit):
        global current_path
        self.ruta_base = current_path
        self.view.window().show_input_panel(
            "Nuevo (terminar en / para carpeta):",
            "",
            self.on_done,
            self.on_change,
            None
        )
    def on_change(self, text):
        if " " in text:
            self.on_done(text)
            self.view.window().run_command("hide_panel", {"cancel": True})            
    def on_done(self, entrada):

        entrada = entrada.strip()

        if not entrada:
            return

        ruta_final = os.path.join(
            self.ruta_base,
            entrada
        )

        try:

            # =====================
            # CREAR CARPETA
            # =====================
            if (
                entrada.endswith("/")
                or entrada.endswith("\\")
            ):

                os.makedirs(
                    ruta_final,
                    exist_ok=True
                )

            # =====================
            # CREAR ARCHIVO
            # =====================
            else:

                with open(ruta_final, "w"):
                    pass

                self.view.window().open_file(
                    ruta_final
                )

            # =====================
            # REFRESCAR
            # =====================
            self.view.run_command(
                "refrescar_lista_archivos"
            )

        except Exception as e:

            sublime.error_message(
                f"Error: {e}"
            )
     
class MenuPluginsPersonalizadosCommand(sublime_plugin.WindowCommand):
    def run(self):
        # Lista de nombres amigables y sus comandos reales
        self.opciones = [
            ["copyPath", "copy_parent_folder_to_clipboard"],
            ["startLine", "start_line"],
            ["endLine", "end_line"],
            ["buscarOn", "buscar_on"],
        ]
        
        # Mostramos el menú desplegable
        self.window.show_quick_panel([opc[0] for opc in self.opciones], self.on_select)

    def on_select(self, indice):
        if indice != -1: # Si no canceló con Esc
            comando = self.opciones[indice][1]
            self.window.run_command(comando)
            self.window.active_view().run_command(comando)
        
class RetrocederCarpetaListaCommand(sublime_plugin.TextCommand):

    def run(self, edit):

        # Verificar que estamos en Lista de Archivos
        if self.view.name() != "Lista de Archivos":
            sublime.status_message(
                "No estás en Lista de Archivos"
            )
            return

        carpeta_actual = self.view.settings().get(
            "explorer_path"
        )

        if not carpeta_actual:
            return

        # Obtener carpeta padre
        carpeta_padre = os.path.dirname(carpeta_actual)

        # Evitar bucle en raíz
        if carpeta_padre == carpeta_actual:
            sublime.status_message(
                "Ya estás en la raíz"
            )
            return

        try:
            contenido = generar_contenido(carpeta_padre)

        except Exception as e:
            sublime.error_message(str(e))
            return

        # Desbloquear buffer
        self.view.set_read_only(False)

        # Reemplazar contenido
        region_total = sublime.Region(
            0,
            self.view.size()
        )

        self.view.replace(
            edit,
            region_total,
            contenido
        )

        # Guardar nueva ruta
        self.view.settings().set(
            "explorer_path",
            carpeta_padre
        )

        # Bloquear otra vez
        self.view.set_read_only(True)

        # Cursor al inicio
        self.view.sel().clear()
        self.view.sel().add(
            sublime.Region(0)
        )

def generar_contenido(carpeta):
    elementos = sorted(os.listdir(carpeta))

    contenido = f"Archivos en: {carpeta}\n"
    contenido += "=" * 50 + "\n"

    for item in elementos:
        ruta = os.path.join(carpeta, item)

        if os.path.isdir(ruta):
            contenido += item + "/\n"
        else:
            contenido += item + "\n"

    return contenido

class CopyParentFolderToClipboardCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        # Obtener la ruta del archivo actual
        file_path = self.view.file_name()
        
        if file_path:
            # Extraer la ruta de la carpeta (parent folder)
            folder_path = os.path.dirname(file_path)
            # Copiar al portapapeles
            sublime.set_clipboard(folder_path)
            # Mostrar mensaje en la barra de estado
            sublime.status_message("Carpeta copiada: " + folder_path)
        else:
            sublime.error_message("El archivo no se ha guardado en el disco todavía.")        
class CustomFoldCommand(sublime_plugin.TextCommand): 
    def run(self, edit):
        window = self.view.window()
        if window :
            window.show_input_panel(
                "nivel indent :",        
                "",            
                self.on_done,
                self.on_change, 
                None
            )
    def on_change(self, text):
        if " " in text:
            self.on_done(text)
            self.view.window().run_command("hide_panel", {"cancel": True})            
    def on_done(self, text) :
        global myvar
        try : 
            level = int(text)
            self.view.run_command("fold_by_level", {"level": level})
        except ValueError :
            sublime.error_message("nivel no valido")
        myvar = 1
        
class ScrollHalfPageCommand(sublime_plugin.TextCommand):
    def run(self, edit, direction="down"):
        # 1. Calcular dimensiones
        line_height = self.view.line_height()
        # viewport_extent()[1] es la altura total visible en píxeles
        visible_lines = self.view.viewport_extent()[1] / line_height
        
        # Cantidad de líneas a saltar (la mitad)
        lines_to_scroll = int(visible_lines / 2)
        
        if direction == "up":
            lines_to_scroll = -lines_to_scroll

                # 2. Mover el Scroll (Viewport)
        current_scroll = self.view.viewport_position()
        new_y = current_scroll[1] + (lines_to_scroll * line_height)
        self.view.set_viewport_position((current_scroll[0], new_y), True)

        # 3. Mover el Cursor (Selection)
        new_sel = []
        for region in self.view.sel():
            # Convertir posición actual a (fila, columna)
            row, col = self.view.rowcol(region.b)
            # Calcular nueva fila asegurándonos de no salirnos del archivo
            new_row = max(0, row + lines_to_scroll)
            
            # Convertir de vuelta a punto de texto (layout)
            new_point = self.view.text_point(new_row, col)
            new_sel.append(sublime.Region(new_point, new_point))

        # Aplicar la nueva posición del cursor
        self.view.sel().clear()
        self.view.sel().add_all(new_sel)
        
class JumpToMatchCommand(sublime_plugin.WindowCommand):
    def run(self):
        self.view = self.window.active_view()
        self.phantom_set = sublime.PhantomSet(self.view, "jump_labels")
        self.matches = []
        self.labels = string.ascii_lowercase # a-z
        
        self.window.show_input_panel(
            "Buscar y Saltar (solo vista actual):", 
            "", 
            None, 
            self.on_change, 
            self.on_cancel
        )

    def get_visible_matches(self, text):
        """Filtra las coincidencias para que solo devuelva las visibles"""
        if not text:
            return []
        
        # Obtener el área que el usuario ve actualmente
        visible_region = self.view.visible_region()
        # Encontrar todas las coincidencias en el archivo
        all_regions = self.view.find_all(text, sublime.IGNORECASE)
        
        # Filtrar solo las que están contenidas en la región visible
        return [r for r in all_regions if visible_region.contains(r)]

    def on_change(self, text):
        global myvar
        global palabra_buscar
        if not text:
            self.view.erase_regions("jump_search")
            self.phantom_set.update([])
            return

        if " " in text:
            parts = text.split(" ")
            search_query = parts[0]
            palabra_buscar = search_query
            jump_char = parts[1] if len(parts) > 1 else ""
            if jump_char:
                myvar = 1
                for label, pos in self.matches:
                    if jump_char.lower() == label:
                        self.view.sel().clear()
                        self.view.sel().add(sublime.Region(pos, pos))
                        self.view.show(pos)
                        self.window.run_command("hide_panel", {"cancel": True})
                        return

            self.render_labels(search_query)
        else:
            # Resaltado solo en la vista actual
            regions = self.get_visible_matches(text)
            self.view.add_regions("jump_search", regions, "comment", "", sublime.DRAW_NO_FILL)
            self.phantom_set.update([])
        update_status(self.view)        

    def render_labels(self, query):
        # Usamos nuestra nueva función de filtrado
        regions = self.get_visible_matches(query)
        phantoms = []
        self.matches = []

        for i, region in enumerate(regions):
            if i >= len(self.labels): break
            
            label = self.labels[i]
            self.matches.append((label, region.begin()))
            
            html = f"""
                <body id="jump-label">
                    <style>
                        .label {{
                            background-color: #56b6c2;
                            color: #282c34;
                            font-weight: bold;
                            padding: 0 3px;
                                border-radius: 3px;
                        }}
                    </style>
                    <span class="label">{label}</span>
                </body>
            """
            phantoms.append(sublime.Phantom(region, html, sublime.LAYOUT_INLINE))
        
        self.phantom_set.update(phantoms)

    def on_cancel(self):
        self.view.erase_regions("jump_search")
        self.phantom_set.update([])

        
class CurrentJumpCommand(sublime_plugin.WindowCommand):
    def run(self):
        self.window.show_input_panel(
            "Saltar (solo vista actual):", 
            "", 
            None, 
            self.on_change, 
            self.on_cancel
        )

        global palabra_buscar
        global myvar
        
        self.view = self.window.active_view()
        self.phantom_set = sublime.PhantomSet(self.view, "jump_labels")
        self.matches = []
        self.labels = string.ascii_lowercase # a-z
        
        text= palabra_buscar

        parts = text.split(" ")
        search_query = parts[0]
        myvar = 0
        self.render_labels(search_query)
    def on_change(self, text):
        global myvar
        if not text:
            self.view.erase_regions("jump_search")
            self.phantom_set.update([])
            return

        myvar = 1
        for label, pos in self.matches:
            if  text.lower() == label:
                self.view.sel().clear()
                self.view.sel().add(sublime.Region(pos, pos))
                self.view.show(pos)
                self.window.run_command("hide_panel", {"cancel": True})
        return
    def get_visible_matches(self, text):
        """Filtra las coincidencias para que solo devuelva las visibles"""
        if not text:
            return []
        
        # Obtener el área que el usuario ve actualmente
        visible_region = self.view.visible_region()
        # Encontrar todas las coincidencias en el archivo
        all_regions = self.view.find_all(text, sublime.IGNORECASE)
        
        # Filtrar solo las que están contenidas en la región visible
        return [r for r in all_regions if visible_region.contains(r)]

    def render_labels(self, query):
        # Usamos nuestra nueva función de filtrado
        regions = self.get_visible_matches(query)
        phantoms = []
        self.matches = []

        for i, region in enumerate(regions):
            if i >= len(self.labels): break
            
            label = self.labels[i]
            self.matches.append((label, region.begin()))
            
            html = f"""
                <body id="jump-label">
                    <style>
                        .label {{
                            background-color: #56b6c2;
                            color: #282c34;
                            font-weight: bold;
                            padding: 0 3px;
                            border-radius: 3px;
                        }}
                    </style>
                    <span class="label">{label}</span>
                </body>
            """
            phantoms.append(sublime.Phantom(region, html, sublime.LAYOUT_INLINE))
        
        self.phantom_set.update(phantoms)

    def on_cancel(self):
        self.view.erase_regions("jump_search")
        self.phantom_set.update([])

class LineWordJumpCommand(sublime_plugin.WindowCommand):
    def run(self):
        self.view = self.window.active_view()
        if not self.view:
            return

        # Usamos la API de Phantoms para crear la línea flotante
        self.phantom_set = sublime.PhantomSet(self.view, "word_jump_labels")
        self.word_map = {}
        self.labels = string.ascii_lowercase + string.ascii_uppercase
        
        self.render_word_labels_overhead()
        
        if not self.word_map:
            self.clean_up()
            return

        self.window.show_input_panel(
            "Saltar a palabra:", 
            "", 
            self.on_done,  
            None,
            self.on_cancel
        )

    def get_word_starts(self, line_text):
        """ Retorna los índices de columna locales (0-indexed) de la línea """
        starts = []
        prev_type = None
        keyword_re = re.compile(r'[\w]') 

        for col, ch in enumerate(line_text):
            if ch.isspace():
                current_type = "space"
            elif keyword_re.match(ch):
                current_type = "keyword"
            else:
                current_type = "symbol"

            if current_type != "space":
                if prev_type is None or prev_type != current_type:
                    starts.append(col)

            prev_type = current_type

        return starts

    def render_word_labels_overhead(self):
        sel = self.view.sel()
        if not sel:
            return
        cursor_point = sel[0].b

        # Obtener línea actual
        current_line = self.view.line(cursor_point)
        line_text = self.view.substr(current_line)
        
        # Obtener las columnas donde empiezan las palabras
        word_cols = self.get_word_starts(line_text)
        if not word_cols:
            return

        # Mapeamos los caracteres globales para el salto final
        for i, col in enumerate(word_cols):
            if i >= len(self.labels):
                break
            self.word_map[self.labels[i]] = current_line.begin() + col

        # --- CONSTRUCCIÓN DE LA LÍNEA VIRTUAL SUPERIOR ---
        # Creamos una cadena de HTML que simula una línea paralela superior
        html_bits = []
        last_pos = 0

        for i, col in enumerate(word_cols):
            if i >= len(self.labels):
                break
            
            # Calculamos cuántos espacios vacíos poner para llegar a la columna de la palabra
            spaces_needed = col - last_pos
            if spaces_needed > 0:
                html_bits.append("&nbsp;" * spaces_needed)
            
            # Añadimos la etiqueta (ocupa teóricamente 1 carácter de ancho si usamos fuentes monoespaciadas)
            label = self.labels[i]
            html_bits.append(f'<span class="w-label">{label}</span>')
            
            # Restamos 1 porque la etiqueta ya ocupa visualmente el espacio de 1 carácter
            last_pos = col + 1 

        html_content = "".join(html_bits)

        # Inyectamos el CSS para que parezca una línea de texto flotando arriba
        html = f'''
        <body id="word-jump-line">
            <style>
                body {{
                    margin: 0;
                    padding: 0;
                }}
                .w-label {{ 
                    background-color: #61afef; 
                    color: #ffffff; 
                    font-weight: bold;
                    border-radius: 2px;
                    font-size: 1em;
                }}
            </style>
            <div>{html_content}</div>
        </body>
        '''

        # Buscamos el inicio de la línea anterior para colgar el layout "BELOW"
        # Si es la primera línea del archivo, usamos la línea actual con un truco visual.
        line_number, _ = self.view.rowcol(current_line.begin())
        
        if line_number > 0:
            # Ponemos el Phantom AL FINAL de la línea anterior para que caiga "abajo" de ella (justo encima de la nuestra)
            prev_line = self.view.line(self.view.text_point(line_number - 1, 0))
            target_region = sublime.Region(prev_line.end(), prev_line.end())
            layout_mode = sublime.LAYOUT_BELOW
        else:
            # Si es la línea 1, lo ponemos al inicio de la línea actual como bloque
            target_region = sublime.Region(current_line.begin(), current_line.begin())
            layout_mode = sublime.LAYOUT_BLOCK

        phantom = sublime.Phantom(target_region, html, layout_mode)
        self.phantom_set.update([phantom])

    def on_done(self, text):
        input_text = text.strip()
        if input_text in self.word_map:
            target_pos = self.word_map[input_text]
            
            # Limpiar selección e ir a la palabra
            self.view.sel().clear()
            self.view.sel().add(sublime.Region(target_pos, target_pos))
            self.view.show(target_pos)
            
        self.clean_up()

    def on_cancel(self):
        self.clean_up()

    def clean_up(self):
        if hasattr(self, 'phantom_set'):
            self.phantom_set.update([])

class RangeSelectCommand(sublime_plugin.WindowCommand):
    def run(self):
        self.view = self.window.active_view()
        if not self.view:
            return

        self.phantom_set = sublime.PhantomSet(self.view, "range_labels")
        self.line_map = {}
        self.labels = string.ascii_lowercase + string.ascii_uppercase
        
        self.render_labels()
        
        self.window.show_input_panel(
            "Saltar (1 letra + Enter) o Rango (2 letras + Enter):", 
            "", 
            self.on_done,  
            self.on_change,
            self.on_cancel
        )

    def render_labels(self):
        visible_region = self.view.visible_region()
        all_lines = self.view.lines(visible_region)
        folded_regions = self.view.folded_regions()  # Obtiene los rangos ocultos por fold
        
        phantoms = []
        self.line_map = {}
        label_index = 0

        for line in all_lines:
            # Si nos quedamos sin letras disponibles, paramos
            if label_index >= len(self.labels): 
                break

            # Verificar si el inicio de la línea está dentro de alguna región plegada
            # (Si está oculta, la ignoramos y no le asignamos letra)
            is_folded = any(folded.contains(line.begin()) for folded in folded_regions)
            if is_folded:
                continue

            label = self.labels[label_index]
            self.line_map[label] = line
            label_index += 1  # Solo avanzamos el índice de la letra si la línea es visible
            
            html = f'<body id="range-label"><style>.label {{ background-color: #e06c75; color: #ffffff; font-weight: bold; padding: 0 3px; border-radius: 2px; }}</style><span class="label">{label}</span></body>'
            
            phantoms.append(sublime.Phantom(
                sublime.Region(line.begin(), line.begin()), 
                html, 
                sublime.LAYOUT_INLINE
            ))
            
        self.phantom_set.update(phantoms)
    def on_change(self, text):
        if " " in text:
            self.on_done(text)
            self.view.window().run_command("hide_panel", {"cancel": True})            

    def ostart_word_selectorn_change(self, text):
        if " " in text:
            self.on_done(text)
            self.view.window().run_command("hide_panel", {"cancel": True})            

    def on_done(self, text):
        global myvar
        global select_mode
        input_text = text.strip()
        length = len(input_text)

        if length == 1:
            char = input_text[0]
            if char in self.line_map:
                target_line = self.line_map[char]
                self.view.sel().clear()
                self.view.sel().add(sublime.Region(target_line.begin(), target_line.begin()))
                self.view.show(target_line.begin())
            myvar = 1
        elif length >= 2:
            start_char = input_text[0]
            end_char = input_text[1]

            if start_char in self.line_map and end_char in self.line_map:
                start_line = self.line_map[start_char]
                end_line = self.line_map[end_char]
                
                point_a = min(start_line.begin(), end_line.begin())
                point_b = max(start_line.end(), end_line.end())
                
                combined_region = sublime.Region(point_b, point_a)
                
                self.view.sel().clear()
                self.view.sel().add(combined_region)
                self.view.show(combined_region)
            myvar = 2
            select_mode = 1
            
        if 'update_status' in globals():
            update_status(self.view)        
        self.clean_up()

    def on_cancel(self):
        self.clean_up()

    def clean_up(self):
        if hasattr(self, 'phantom_set'):
            self.phantom_set.update([])  
class GCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar
        
        if myvar == 0 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit, pos, "g")
            self.view.window().run_command("auto_complete")
                
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"0")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "{}")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
        elif myvar == 2:
            myvar = 0
            self.view.window().run_command("find_open_tabs")
            
        update_status(self.view)        
class SCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "s")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, ".")
            myvar = 0    
        elif myvar == 2:        
            self.view.run_command("buscar_on")
        elif myvar == 1 :            
            self.view.run_command("save")
        update_status(self.view)    
        
class QCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "q")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "#")
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("move_to" , {"to":"eol", "extend":False})
            self.view.run_command("unfold")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            
        elif myvar == 2:
            self.view.run_command("unfold_all")
            myvar = 1
            
        update_status(self.view)    
class WCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "w")
                
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, ",")
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("paste")
        update_status(self.view)    
class ECommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "e")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "$")
            myvar = 0    
        elif myvar == 1:       
            myvar = 0
            self.view.window().run_command("start_word_selector")
            
        update_status(self.view)    
class RCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "r")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "()")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
        elif myvar == 1:        
            myvar = 0
            self.view.window().run_command("open_terminal_buffer")
        update_status(self.view) # pp
class TCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "t")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "-")
            myvar = 0    
        elif myvar == 1 or myvar == 2:        
            self.view.window().run_command("jump_to_match")
            myvar = 0
        update_status(self.view)    
class ICommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar , select_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "i")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "+")
            myvar = 0    
        elif myvar == 1:
            myvar = 2             
            select_mode = 0
        update_status(self.view)    

class VCommand(sublime_plugin.TextCommand):        

    def run(self, edit):
        global myvar
        global select_mode 
        global buscar_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "v")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "*")
            myvar = 0    
        elif myvar == 1:        
            self.view.window().run_command("current_jump")
        elif myvar == 2 :
            self.view.window().run_command("slurp_find_string")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 1
            select_mode = 0
            buscar_mode= 3            
        update_status(self.view)    
class StartLineCommand(sublime_plugin.TextCommand):
    def run(self,edit):
        global myvar 
        global select_mode
        myvar = 1        
        select_mode = 0
        self.view.run_command("move_to", {"to":"bof","extend": False})
        update_status(self.view)    
class EndLineCommand(sublime_plugin.TextCommand):
    def run(self,edit):
        global myvar 
        global select_mode
        myvar = 1        
        select_mode = 0
        self.view.run_command("move_to", {"to":"eof","extend": False})
        update_status(self.view)    
  
class BuscarOnCommand(sublime_plugin.TextCommand):
    def run(self,edit):
        global myvar 
        global select_mode
        global buscar_mode
        myvar = 1        
        select_mode = 0
        buscar_mode = 3
        self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
        update_status(self.view)    
        sublime.status_message("BUSCAR ON")
 
class ACommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "a")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, ":")
            myvar = 0    
        else:        
            myvar = 0
        update_status(self.view)    


class DCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "d")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "=")
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("save_line_position")
        elif myvar == 2 :
            myvar = 1
            self.view.run_command("move_to" , {"to":"eol", "extend":False})
        
        update_status(self.view)    


class FCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "f")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "/")
            myvar = 0    
        elif myvar == 1 or myvar == 2:
            myvar = 0
            self.view.run_command("move_to", {"to": "hardbol", "extend": False})
            self.view.window().run_command("range_select")
        update_status(self.view)    


class CCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global select_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "c")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, '""')
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("select_to_saved_line")
            select_mode=1
            myvar = 2
        update_status(self.view)    


class ZCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "z")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "<")
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("fold")
        elif myvar == 2:
            self.view.run_command("custom_fold")
            myvar = 3
        update_status(self.view)    


class XCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar,char_abajo
        if myvar == 0 :
            # Inserta 's'
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit, pos, "x")  
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "&")
            myvar = 0 
        elif myvar == 1:        
            self.view.run_command("run_macro_file", {"file": "res://Packages/Default/Delete Line.sublime-macro"})
        elif myvar == 2 :
            myvar = 0
            char_abajo= "navegar"
            self.view.window().run_command("mini_explorer")
        update_status(self.view)    

class NCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global select_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "n")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, ">")
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("find_under_expand")
            myvar = 2
            select_mode = 1
        elif myvar == 2:
            self.view.window().run_command("close_pane")
            self.view.window().run_command("close")
            myvar = 1        
        
        update_status(self.view)    

class MCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global sub_char
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "m")
            self.view.window().run_command("auto_complete")
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"8")
        elif myvar == 4:
            sub_char = 1
        elif myvar == 1:        
            self.view.window().run_command("focus_neighboring_group")
            
        elif myvar == 2:
            myvar = 1
            self.view.window().run_command("clone_file")
            self.view.window().run_command("move_or_clone_to_bottom")            
            
        update_status(self.view)    

class GionCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0 :
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": True})
            self.view.run_command("upper_case")
            self.view.run_command("move", {"by": "characters", "forward": True, "extend": False})
        update_status(self.view)    
class BCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global sub_char
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "b")
            self.view.window().run_command("auto_complete")
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"9")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                if sub_char == 0:
                    self.view.insert(edit, pos, "!")
                else :
                    self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
                    sub_char = 0
            myvar = 0    
        elif myvar == 1:        
            self.view.window().run_command("next_view")
            # self.view.window().run_command("focus_neighboring_group")
        elif myvar == 2:
            self.view.window().run_command("set_layout", {"cols": [0.0, 1.0], "rows": [0.0, 0.5, 1.0], "cells": [[0, 0, 1, 1], [0, 1, 1, 2]]})
            myvar = 1
        update_status(self.view)    


class UCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global sub_char
        global select_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "u")
            self.view.window().run_command("auto_complete")
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"6")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                if sub_char == 0:
                    self.view.insert(edit, pos, ";")
                else :
                    self.view.insert(edit, pos, "\\")
                    sub_char = 0
            myvar = 0    
        elif myvar == 1 :        
            select_mode = 0
            self.view.run_command("copy")
        elif myvar == 2 :
            self.view.run_command("copy")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 1
            select_mode = 0
         
        update_status(self.view)    


class OCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global sub_char
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "o")
            self.view.window().run_command("auto_complete")
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"5")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                if sub_char == 0:
                    self.view.insert(edit, pos, "@")
                else :
                    self.view.insert(edit, pos, "|")
                    sub_char = 0
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("move", {"by": "lines", "forward": True})
        update_status(self.view)    


class PCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global sub_char
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "p")
            self.view.window().run_command("auto_complete")
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"4")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "[]")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
                                    
        elif myvar == 1:        
            self.view.run_command("move", {"by": "lines", "forward": False})
        elif myvar == 2:
            myvar = 0
            self.view.run_command("indent_selector")
        update_status(self.view)    


class JCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global buscar_mode 
        global sub_char
        global select_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "j")
            self.view.window().run_command("auto_complete")
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"3")
        elif myvar == 4:
            myvar = 3    
        elif myvar == 1 or myvar == 2:        
            viewport  = self.view.window()
            self.view.window().run_command("show_panel", {
            "panel": "find",
            "reverse": False
            })
            self.view.window().run_command("left_delete")
            myvar = 0
            buscar_mode = 2
            select_mode = 0
        elif myvar == 5 : 
            myvar = 0
            self.view.window().run_command("sublime_pin_picker")

        update_status(self.view)    
        
class ViewVariablesCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar
        global buscar_mode
        global select_mode
        print(f"myvar = {myvar}")
        print(f"buscar_mode = {buscar_mode}")
        print(f"select_mode = {select_mode}")
class BackCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar
        global buscar_mode
        global select_mode
        if myvar == 0 or myvar == 3:
            view = self.view
            for region in view.sel():
                pos = region.begin()
                if pos == 0:
                    continue
                erase_region = sublime.Region(pos - 1, pos)
                view.erase(edit, erase_region)
                
        elif myvar == 1 and buscar_mode == 3:
            self.view.window().run_command("find_next")
        elif myvar == 1 and buscar_mode == 1 :
            sublime.set_timeout(lambda: self.view.run_command("redo"), 0)
        elif myvar == 2 and select_mode == 0 :
            self.view.window().run_command("scroll_half_page", {"direction": "up"})
        elif myvar == 2 and select_mode == 1 :
            self.view.window().run_command("left_delete")
            myvar = 1
        update_status(self.view)    

class KCommand(sublime_plugin.TextCommand):        

    def run(self, edit):
        global myvar
        global select_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "k")
            self.view.window().run_command("auto_complete")
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"2")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "_")
            myvar = 0    
        elif myvar == 1:        
                self.view.run_command(
                    "move_to",
                    {
                        "to": "bol",
                        "extend": True
                    }
                )
                myvar = 2
                select_mode = 1
        elif myvar == 2:
            myvar = 0
            self.view.window().run_command("find_recent_files")
        
        update_status(self.view)    

class LCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar, sub_char , viewport
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "l")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "''")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
        elif myvar == 1:        
            self.view.window().run_command(
                "run_macro_file",
                {
                    "file": "res://Packages/Default/Delete to Hard EOL.sublime-macro"
                }
            )
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"1")
        elif myvar == 2 :
            if viewport:
                sublime.set_timeout(
                    lambda:self.view.window().focus_view(viewport),100
                )
            myvar = 1
        
        update_status(self.view)    

class YCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global sub_char
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "y")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "%")
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("save")
        update_status(self.view)    

class HCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar, viewport , sub_char
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "h")
            self.view.window().run_command("auto_complete")
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "?")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
        elif myvar == 1:        
            self.view.window().run_command("cmd_terminus")
            #self.view.run_command("seleccionar_por_letras")
        elif myvar == 2:        
            #self.view.run_command("expand_selection", {"to": "scope"})
            if viewport:
                sublime.set_timeout(
                    lambda:self.view.window().focus_view(viewport),100
                )
                myvar = 1
            print("return viewport")
        update_status(self.view)    

class SpaceCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar
        global buscar_mode
        new_sel = []
        if myvar == 0 and buscar_mode == 2 :
            self.view.window().run_command("hide_panel", {"cancel": True})
            myvar = 1
            buscar_mode = 3
        elif myvar == 1 and buscar_mode == 3 :  
            self.view.window().run_command("find_prev")
        elif myvar == 1 and buscar_mode == 1 :
            sublime.set_timeout(lambda: self.view.run_command("undo"), 0)

        elif myvar == 4:
            self.view.run_command("move_to", {"to": "bol", "extend": False})
            for region in self.view.sel():
                line = self.view.line(region)
                line_content = self.view.substr(line)
                indentacion = ""
                for char in line_content:
                    if char in " \t":
                        indentacion += char
                    else : 
                        break
                insert_pos = line.end()
                text_to_insert= "\n" + indentacion
                
                self.view.insert(edit,insert_pos,text_to_insert)
            myvar = 0
            self.view.run_command("move", {"by": "lines", "forward": True, "extend": False})                
        elif myvar == 2 :
            self.view.window().run_command("scroll_half_page", {"direction": "down"})
        else:
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit, pos, " ")
        update_status(self.view)        

class TabCommand(sublime_plugin.TextCommand):
    def run(self,edit):
        global myvar
        if myvar == 3 or myvar == 0:
            myvar = 4
        elif myvar == 4 :
            self.view.run_command("move", {"by": "characters", "forward": True, "extend": False})
            myvar = 0
        
        update_status(self.view)
class ToggleMyvarCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar
        global buscar_mode

        if myvar == 0 and buscar_mode==1:
            myvar = 1
            select_mode = 0
        elif myvar == -2:
            # Cierra el panel de búsqueda
            self.view.run_command("move", {"by": "characters", "forward": True})
            myvar = 1
        else:
            myvar = 1
            buscar_mode=1
            select_mode = 0
        window = sublime.active_window()
        view = window.active_view() if window else None
        update_status(view)
class EnterCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar
        if myvar == 1:
            #self.view.window().run_command("menu_plugins_personalizados")            
            myvar = 5
        elif myvar== 3 or myvar == 2 :
            myvar = 0
            self.view.window().run_command("menu_plugins_personalizados")
        elif myvar == 0:
            self.view.run_command("commit_completion")
        elif myvar == 4:         
            for region in self.view.sel():
                line = self.view.line(region.begin())
                line_content = self.view.substr(line)
                actual_indent_str = line_content[:len(line_content) - len(line_content.lstrip())]
                snippet = "\n" + actual_indent_str + "    " + "\n" + actual_indent_str
                self.view.insert(edit, region.begin(), snippet)
                pos_intermedia = region.begin() + len(actual_indent_str) + 5 
                self.view.sel().clear()
                self.view.sel().add(sublime.Region(pos_intermedia, pos_intermedia))
            myvar = 0            
        update_status(self.view)
