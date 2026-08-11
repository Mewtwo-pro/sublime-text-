import sublime
import sublime_plugin
import string
import re
import os
import shutil
import subprocess
import json
import sys
myvar = 1  # variable global
current_path = "."
buscar_mode = 1
viewport = None
sub_char = 0
select_mode = 0
context_input = "git_remote"

palabra_buscar = "def"
char_abajo = "a"
char_arriba = "a"
saved_line = 1
enter_mode= 1
startLinesel= 1
endLinesel = 2

class AbrirArchivoCommitGitCommand(sublime_plugin.WindowCommand):

  def run(self, commit_hash="94fd0b4"):
    window = self.window
    view = window.active_view()

    if not view or not view.file_name():
      sublime.status_message("No hay un archivo activo guardado en disco.")
      return

    file_name = view.file_name()
    local_path = os.path.dirname(file_name)
    file_dir = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], 
        cwd=local_path,
        stderr=subprocess.PIPE,
        text=True,
    ).strip()    
    rel_path = self.get_relative_path(file_dir, file_name)
    
    if not rel_path:
      sublime.status_message("El archivo no pertenece a un repositorio Git.")
      return

    # Verificar si el archivo existía en ese commit
    if not self.file_exists_in_commit(file_dir, commit_hash, rel_path):
      sublime.status_message(
          f"El archivo no pertenece o no existía en el commit {commit_hash}."
      )
      return

    # Obtener el contenido del archivo en ese commit específico
    content = self.get_file_content_from_commit(
        file_dir, commit_hash, rel_path
    )

    if content is not None:
      # Crear una nueva pestaña
      new_view = window.new_file()
      new_view.set_name(f"{os.path.basename(file_name)} @ {commit_hash}")
      new_view.run_command("append", {"characters": content})

      # Copiar la sintaxis del archivo original si es posible
      if view.syntax():
        new_view.set_syntax_file(view.syntax().path)

      # Marcar como solo lectura y evitar prompt de guardado
      new_view.set_read_only(True)
      new_view.set_scratch(True)
    else:
      sublime.status_message("No se pudo leer el contenido del commit.")

  def get_relative_path(self, cwd, file_path):
    try:
      top_level = subprocess.run(
          ["git", "rev-parse", "--show-toplevel"],
          cwd=cwd,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      ).stdout.strip()
      return os.path.relpath(file_path, top_level).replace("\\", "/")
    except Exception:
      return None

  def file_exists_in_commit(self, cwd, commit_hash, rel_path):
    result = subprocess.run(
        ["git", "ls-tree", "-r", commit_hash, "--name-only"],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode != 0:
      return False
    files = result.stdout.splitlines()
    return rel_path in files

  def get_file_content_from_commit(self, cwd, commit_hash, rel_path):
    try:
      result = subprocess.run(
          ["git", "show", f"{commit_hash}:{rel_path}"],
          cwd=cwd,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      )
      return result.stdout
    except Exception:
      return None
class GitExplorerCommand(sublime_plugin.WindowCommand):

  def run(self):
    # Obtener la vista del archivo actual
    view = self.window.active_view()
    self.current_view= self.window.active_view()
    
    if not view or not view.file_name():
      sublime.status_message("GitExplorer: No hay un archivo activo para evaluar.")
      return

    # Obtener el directorio del archivo actual
    file_path = view.file_name()
    self.cwd = os.path.dirname(file_path)

    # 1. Verificar si hay un repositorio Git inicializado
    if not self.is_git_repo():
      # CORREGIDO: Usando ok_cancel_dialog en lugar de ok_cancel_box
      if sublime.ok_cancel_dialog(
          "No se encontró un repositorio Git en este directorio.\n¿Deseas"
          " inicializar uno ahora?",
          "Sí, inicializar",
      ):
        self.init_git_repo()
      return

    # 2. Si existe el repo, mostrar opciones principales
    self.opciones = [
        ["Ver ramas de Git", "Muestra todas las ramas locales y remotas"],
        [
            "Ver commits de la rama actual",
            "Muestra el historial de la rama en curso",
        ],
        ["git add files" , " select file"],
        ["new commit" , "crea nuevo commit"],
        ["new rama" , "crea nueva rama"],
        ["github" , "publicar en github"],
        ["git ls " , "ver los files agregados con git add"],
    ]

    self.window.show_quick_panel(
        [opc for opc in self.opciones], self.on_select_main_option
    )

  def is_git_repo(self):
    try:
      result = subprocess.run(
          ["git", "rev-parse", "--is-inside-work-tree"],
          cwd=self.cwd,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      )
      return result.stdout.strip() == "true"
    except (subprocess.CalledProcessError, FileNotFoundError):
      return False

  def init_git_repo(self):
    try:
      subprocess.run(
          ["git", "init"],
          cwd=self.cwd,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      ) 
      subprocess.run(
          ["git", "checkout", "-b" , "root"],
          cwd=self.cwd,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
         text=True,
          check=True,
      )
      sublime.message_dialog(
          "¡Repositorio Git inicializado correctamente con éxito!"
      )
      # Volver a ejecutar el comando una vez creado
      self.run()
    except subprocess.CalledProcessError as e:
      sublime.error_message(f"Error al inicializar Git:\n{e.stderr}")

  def on_select_main_option(self, index):
    if index == -1:
      return  # Cancelado

    if index == 0:
      self.show_branches()
    elif index == 1:
      self.show_commits()
    elif index == 2:
      self.git_add_files(self.cwd)
    elif index == 3:
      self.create_new_commit()
    elif index == 4:
      self.create_new_rama()
    elif index == 5:
      self.github()
    elif index == 6:
      self.git_ls_files()
  def git_ls_files(self):
    file_dir = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], 
        cwd=self.cwd,
        stderr=subprocess.PIPE,
        text=True,
    ).strip()    
    try:
      result = subprocess.run(
          ["git", "ls-files"],
          cwd=file_dir,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      )
      branches = [line.strip() for line in result.stdout.splitlines()]

      self.branches_list = branches
      self.window.show_quick_panel(
          [[b] for b in branches], self.git_remove_ls
      )
    except subprocess.CalledProcessError as e:
      sublime.error_message(f"Error al obtener las ramas:\n{e.stderr}")  
  def git_remove_ls(self, index) :
        if index != -1: # Si no canceló con Esc
            name_item = self.branches_list[index]
            try:
              subprocess.run(
                  ["git", "rm", "--cached" , name_item],
                  cwd=self.cwd,
                  stdout=subprocess.PIPE,
                  stderr=subprocess.PIPE,
                  text=True,
                  check=True,
              )
              sublime.message_dialog(
                  f" {name_item} removido "
              )
            except subprocess.CalledProcessError as e:
              sublime.error_message(f"Error al inicializar Git:\n{e.stderr}")
  def show_branches(self):
    try:
      result = subprocess.run(
          ["git", "branch", "-a"],
          cwd=self.cwd,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      )
      branches = [line.strip() for line in result.stdout.splitlines()]

      self.branches_list = branches
      self.window.show_quick_panel(
          [[b] for b in branches], self.on_select_branch
      )
    except subprocess.CalledProcessError as e:
      sublime.error_message(f"Error al obtener las ramas:\n{e.stderr}")

  def show_commits(self):
    try:
      result = subprocess.run(
        "git log --decorate --oneline | awk '/\\(/ {c++; if(c==2) exit} {print}'",
        shell=True,
        cwd=self.cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
      )
      commits = [line.strip() for line in result.stdout.splitlines()]

      if not commits:
        sublime.message_dialog(
            "No hay commits en esta rama todavía o está vacía."
        )
        return

      self.commits_list = commits
      self.window.show_quick_panel(
          [[c] for c in commits], self.on_select_commit
      )
    except subprocess.CalledProcessError as e:
      sublime.error_message(f"Error al obtener los commits:\n{e.stderr}")

    
  def on_select_branch(self, index):
    if index == -1:
      return

    raw_branch = self.branches_list[index]
    selected_branch = raw_branch.replace("*", "").strip()

    if selected_branch.startswith("remotes/"):
      parts = selected_branch.split("/")
      if len(parts) > 2:
        selected_branch = parts[-1]

    # Intentar hacer el switch
    success, error_msg = self.try_switch_branch(selected_branch)

    if not success:
      # Si falla por cambios locales, preguntar si desea hacer stash automático
      if "would be overwritten" in error_msg or "local changes" in error_msg:
        if sublime.ok_cancel_dialog(
            " hacer un 'stash' y cambiar de rama"
        ):
          try:
            # 1. Guardar cambios en stash
            subprocess.run(
                [
                    "git",
                    "stash",
                    "push",
                    "-m",
                    "Auto-stash por GitExplorer en Sublime",
                ],
                cwd=self.cwd,
                check=True,
            )
            # 2. Reintentar switch
            success_retry, err_retry = self.try_switch_branch(selected_branch)
            if success_retry:
              # 3. Aplicar stash en la nueva rama
              subprocess.run(
                  ["git", "stash", "pop"], cwd=self.cwd, capture_output=True
              )
              sublime.message_dialog(
                  f"¡Cambiado a '{selected_branch}' y cambios restaurados con"
                  " éxito!"
              )
            else:
              sublime.error_message(f"No se pudo cambiar de rama: {err_retry}")
          except subprocess.CalledProcessError as stash_err:
            sublime.error_message(
                f"Error al procesar el stash: {stash_err}"
            )
      else:
        sublime.error_message(f"No se pudo cambiar de rama:\n{error_msg}")

  def try_switch_branch(self, branch_name):
    try:
      subprocess.run(
          ["git", "switch", branch_name],
          cwd=self.cwd,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      )
      sublime.status_message(f"Cambiado a la rama: {branch_name}")
      return True, ""
    except subprocess.CalledProcessError as e:
      # Fallback a checkout antiguo
      try:
        subprocess.run(
            ["git", "checkout", branch_name],
            cwd=self.cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        sublime.status_message(f"Cambiado a la rama: {branch_name}")
        return True, ""
      except subprocess.CalledProcessError as err:
        return False, err.stderr.strip()
  def on_select_commit(self, index):
        self.index_commit = index
        opciones = [
            ["view files commit" , "muestra los files"],
            ["open commit in file" , "abrin en un buffer el commit actual"],
            ["copy commit to all files" , "modifica todo los files del commit"],
            ["copy commit to current file" , "modifica el contenido actual con el commit"],
        ]

        self.window.show_quick_panel(
            [opc for opc in opciones], self.opciones_commit
        )
  def opciones_commit(self, index):
        if index == -1:
          return  # Cancelado
        if index == 0:
          self.view_files_to_commit(self.index_commit)
        elif index == 1 :
         self.open_commit_buffer(self.index_commit)
        elif index == 2 :
         self.copy_commit_all_files(self.index_commit)
        elif index == 3 :
         self.copy_commit_current_file(self.index_commit)
  def copy_commit_all_files(self, index):
    selected_line = self.commits_list[index]
    commit_hash = selected_line.split()[0]  
    view =self.current_view
    file_name = view.file_name()
    local_path = os.path.dirname(file_name)
    file_dir = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], 
        cwd=local_path,
        stderr=subprocess.PIPE,
        text=True,
    ).strip()    
    if not view or not view.file_name():
      sublime.status_message("No hay un archivo activo guardado en disco.")
      return
    try:
      subprocess.run(
          ["git", "checkout", commit_hash, "--" , "."],
          cwd=file_dir,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      )
      sublime.message_dialog(
          "current file actualizado"
      )
    except subprocess.CalledProcessError as e:
      sublime.error_message(f"Error Git:\n{e.stderr}")

  def copy_commit_current_file(self, index):
    selected_line = self.commits_list[index]
    commit_hash = selected_line.split()[0]  
    view =self.current_view
    file_name = view.file_name()
    local_path = os.path.dirname(file_name)
    file_dir = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], 
        cwd=local_path,
        stderr=subprocess.PIPE,
        text=True,
    ).strip()    
    if not view or not view.file_name():
      sublime.status_message("No hay un archivo activo guardado en disco.")
      return
    rel_path = os.path.relpath(file_name, file_dir).replace("\\", "/")
    if not rel_path:
      sublime.status_message("El archivo no pertenece a un repositorio Git.")
      return

    try:
      subprocess.run(
          ["git", "checkout", commit_hash, "--" , rel_path],
          cwd=file_dir,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      )
      sublime.message_dialog(
          "current file actualizado"
      )
    except subprocess.CalledProcessError as e:
      sublime.error_message(f"Error Git:\n{e.stderr}")

    
  def open_commit_buffer(self, index):
    selected_line = self.commits_list[index]
    commit_hash = selected_line.split()[0]  
    self.current_view.window().run_command(
        "abrir_archivo_commit_git", 
        {"commit_hash": commit_hash}
    )
    
  def view_files_to_commit(self, index):
    if index == -1:
      return

    # El formato del log es tipo "a1b2c3d Mensaje del commit". Extraemos solo el hash (primer elemento).
    selected_line = self.commits_list[index]
    commit_hash = selected_line.split()[0]

    sublime.status_message(f"Analizando commit: {commit_hash}")

    try:
      # Obtener la lista de archivos modificados/añadidos en ese commit específico
      result = subprocess.run(
          ["git", "show", "--name-only", "--pretty=", commit_hash],
          cwd=self.cwd,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          text=True,
          check=True,
      )
      files = [line.strip() for line in result.stdout.splitlines() if line.strip()]

      if not files:
        sublime.message_dialog("Este commit no contiene archivos registrados.")
        return

      # Guardamos la lista temporalmente en la instancia para usarla al seleccionar un archivo
      self.current_commit_files = files

      # Mostramos un nuevo quick panel con los archivos del commit
      self.window.show_quick_panel(
          [[f"Archivo: {f}"] for f in files], self.on_select_commit_file
      )

    except subprocess.CalledProcessError as e:
      sublime.error_message(f"Error al obtener los archivos del commit:\n{e.stderr}")

  def on_select_commit_file(self, index):
    if index == -1:
      return
    selected_file = self.current_commit_files[index]
    sublime.status_message(f"Archivo seleccionado del commit: {selected_file}")
    
  def git_add_files(self, path_work) : 
        global myvar, acept_input
        myvar = 0
        acept_input = 1

        self.edit_mode = 1  # 1: Open, 2: Rename, 3: Delete, 4: New
        self.current_folder = path_work
        try:
            folder_entries = os.listdir(self.current_folder)
        except Exception as e:
            sublime.error_message(f"No se pudo leer la carpeta:\n{str(e)}")
            return

        # Separar y ordenar carpetas y archivos para una mejor visualización
        folders = []
        files = []
        for entry in folder_entries:
            full_path = os.path.join(self.current_folder, entry)
            if os.path.isdir(full_path):
                folders.append(full_path)
            elif os.path.isfile(full_path):
                files.append(full_path)

        # Guardamos los elementos combinados (primero carpetas, luego archivos)
        self.entries_in_folder = folders + files

        # 3. Construir los items del panel
        items = []
        
        # Traducir el modo actual para mostrarlo en la etiqueta
        modos_texto = {1: "OPEN", 2: "RENAME", 3: "ELIMINAR", 4: "NUEVO FILE/CARPETA"}
        modo_actual = modos_texto.get(self.edit_mode, "OPEN")

        # Si el modo activo es 4 al iniciar el comando, abrimos el input directo en lugar de mostrar la lista
        if self.edit_mode == 4:
            self.prompt_new_item()
            return

        # 1. Opción para retroceder de nivel (..) al INICIO si existe
        parent_folder = os.path.dirname(self.current_folder)
        can_go_back = parent_folder != self.current_folder
        self.has_parent_option = can_go_back
        
        if can_go_back:
            items.append(sublime.QuickPanelItem(
                trigger="..",
                details=f"Directorio superior: {self.current_folder}",
                annotation="CARPETA PADRE"
            ))

        # 2. Llenar con las carpetas
        for f in folders:
            name = os.path.basename(f) + "/"
            items.append(sublime.QuickPanelItem(
                trigger=name,
                details=f"Modo activo: {modo_actual}",
                annotation="Carpeta"
            ))

        for f in files:
            name = os.path.basename(f)
            items.append(sublime.QuickPanelItem(
                trigger=name,
                details=f"Modo activo: {modo_actual}",
                annotation="Archivo"
            ))
        items.append(sublime.QuickPanelItem(
            trigger="./",
            details=f"agregar todo el contenido de la carpeta",
            annotation="CONFIG"
        ))

        self.window.show_quick_panel(items, self.add_select)
  def add_select(self, index) :
        total_items_count = (1 if self.has_parent_option else 0) + len(self.entries_in_folder) + 1
        if index == total_items_count - 1:
            try:
              subprocess.run(
                  ["git", "add" , "."],
                  cwd=self.cwd,
                  stdout=subprocess.PIPE,
                  stderr=subprocess.PIPE,
                  text=True,
                  check=True,
              )
              sublime.message_dialog(
                  "git add . - all files agregados"
              )
            except subprocess.CalledProcessError as e:
              sublime.error_message(f"Error al inicializar Git:\n{e.stderr}")
            return
            
        entry_index = index - 1
        selected_item = self.entries_in_folder[entry_index]
        is_directory = os.path.isdir(selected_item)
        if index == -1 : 
            return 
        if index == 0:
            self.current_folder = os.path.dirname(self.current_folder)
            self.git_add_files(self.current_folder)
        else :
            if is_directory :         
                mensaje = f"entrar a la carpeta o hacer git add de la carpeta"
                usar_existente = sublime.ok_cancel_dialog(mensaje, "entrar")
                if usar_existente:
                    self.git_add_files(selected_item)
                else:
                    ruta_relativa = os.path.relpath(selected_item, self.cwd)
                    print(ruta_relativa)
                    try:
                      subprocess.run(
                          ["git", "add", ruta_relativa],
                          cwd=self.cwd,
                          stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,
                          text=True,
                          check=True,
                      )
                      sublime.message_dialog(
                          "git add "
                      )
                    except subprocess.CalledProcessError as e:
                      sublime.error_message(f"Error al inicializar Git:\n{e.stderr}")
            else : 
                ruta_relativa = os.path.relpath(selected_item, self.cwd)
                print(ruta_relativa)
                try:
                  subprocess.run(
                      ["git", "add", ruta_relativa],
                      cwd=self.cwd,
                      stdout=subprocess.PIPE,
                      stderr=subprocess.PIPE,
                      text=True,
                      check=True,
                  )
                  sublime.message_dialog(
                      "git add "
                  )
                except subprocess.CalledProcessError as e:
                  sublime.error_message(f"Error al inicializar Git:\n{e.stderr}")
          
  def github(self):
    try:
        # 1. Verificar si ya existe un remote 'origin'
        resultado = subprocess.check_output(
            ["git", "remote", "get-url", "origin"], 
            cwd=self.cwd,
            stderr=subprocess.PIPE,
            text=True,
        ).strip()
    
        print(f"El remoto ya existe: {resultado}")
        
        # Mostrar cuadro de diálogo interactivo en Sublime Text
        mensaje = f"El remote 'origin' ya existe:\n{resultado}\n\n¿Deseas usar este link?"
        
        # ok_cancel_dialog retorna True si haces clic en OK (Sí) y False si haces clic en Cancelar (No)
        usar_existente = sublime.ok_cancel_dialog(mensaje, "Sí, usar este")
        
        if usar_existente:
            print("Se usará el link existente.")
            self.git_push()
        else:
            print("Eliminando el remote actual para configurar uno nuevo...")
            # Ejecutamos el comando para remover el origin
            subprocess.run(["git", "remote", "remove", "origin"], cwd=self.cwd, check=True)
            # Llamamos a tu función para poner un nuevo link
            self.git_url()

    except subprocess.CalledProcessError:
        print("El remoto 'origin' no está configurado.")
        self.git_url()


  def git_url(self):
        def al_change (nombre_item) : 
            if nombre_item[-1] == " ":
                clear_name = nombre_item.rstrip()
                al_crear(clear_name)
        def al_crear(nombre_item):
            if not nombre_item:
                return
            try:
                subprocess.run(
                    ["git", "remote", "add" , "origin" , nombre_item],
                    cwd=self.cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=True,
                )
                self.input_view.window().run_command("hide_panel", {"cancel": True})
                self.git_push()
            except Exception as e:
                sublime.error_message(f"Error al crear: {e}")
        self.input_view = self.window.show_input_panel(
            "link de github : ", 
            "", 
            al_crear, 
            al_change,
            None 
        )
  def git_push(self):
        try:
            rama_actual = subprocess.check_output(["git", "branch", "--show-current"], 
                cwd=self.cwd,
                stderr=subprocess.PIPE,
                text=True,
            ).strip()
            subprocess.run(
                ["git", "push", "-u" , "origin" , rama_actual],
                cwd=self.cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True,
            )
            sublime.message_dialog(
                "github publicado"
            )
        except Exception as e:
            sublime.error_message(f"Error al crear: {e}")

  def create_new_rama(self):
        def al_change (nombre_item) : 
            if nombre_item[-1] == " ":
                clear_name = nombre_item.rstrip()
                al_crear(clear_name)
        def al_crear(nombre_item):
            if not nombre_item:
                return
            try:
                subprocess.run(
                    ["git", "checkout", "-b" , nombre_item],
                    cwd=self.cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                   text=True,
                    check=True,
                )
                sublime.message_dialog(
                    "rama creada y switch"
                )
                self.input_view.window().run_command("hide_panel", {"cancel": True})
            except Exception as e:
                sublime.error_message(f"Error al crear: {e}")
        self.input_view = self.window.show_input_panel(
            "nueva Rama : ", 
            "", 
            al_crear, 
            al_change,
            None 
        )
  def create_new_commit(self):
        def al_change (nombre_item) : 
            if nombre_item[-1] == " ":
                clear_name = nombre_item.rstrip()
                al_crear(clear_name)
        def al_crear(nombre_item):
            if not nombre_item:
                return
            try:
                subprocess.run(
                    ["git", "commit", "-am" , nombre_item],
                    cwd=self.cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                   text=True,
                    check=True,
                )
                sublime.message_dialog(
                    "commit creado "
                )
                self.input_view.window().run_command("hide_panel", {"cancel": True})
            except Exception as e:
                sublime.error_message(f"Error al crear: {e}")
        self.input_view = self.window.show_input_panel(
            "nuevo commint : ", 
            "", 
            al_crear, 
            al_change,
            None 
        )
class CenterCursorHorizontalOnlyCommand(sublime_plugin.TextCommand):
  def run(self, edit):
    sel = self.view.sel()
    if not sel:
      return

    pt = sel[0].b
    cursor_px, _ = self.view.text_to_layout(pt)

    visible_rect = self.view.visible_region()
    viewport_pos = self.view.viewport_position()
    viewport_extent = self.view.viewport_extent()

    new_x = cursor_px - (viewport_extent[0] / 2)
    new_y = viewport_pos[1]

    self.view.set_viewport_position((new_x, new_y))

class SelectBetweenCharsCommand(sublime_plugin.TextCommand):

  def run(self, edit):
    self.view.window().show_input_panel(
        "Buscar (ej: ab): ", "", self.on_done, self.on_change, None
    )
  def on_change(self, text):
        if " " in text:
            clean = text.replace(" " , "")
            self.view.window().run_command("hide_panel", {"cancel": True})            
            self.on_done(clean)
  def on_done(self, input_str):
    global myvar , select_mode
    chars = [c for c in input_str if not c.isspace()]

    if len(chars) < 2:
      sublime.status_message("Debe ingresar dos letras")
      return

    char_back = chars[0]
    char_forward = chars[1]

    sel = self.view.sel()
    if not sel:
      return
    cursor_pos = sel[0].begin()

    full_text = self.view.substr(sublime.Region(0, self.view.size()))

    # Buscar hacia atrás el primer carácter
    start_pos = None
    i = cursor_pos - 1
    while i >= 0:
      if full_text[i] == char_back:
        start_pos = i + 1
        break
      i -= 1

    if start_pos is None:
      sublime.status_message(f"No se encontró '{char_back}' hacia atrás")
      return

    end_pos = None
    i = cursor_pos
    while i < len(full_text):
      if full_text[i] == char_forward:
        end_pos = i
        break
      i += 1
    if end_pos is None:
      sublime.status_message(f"No se encontró '{char_forward}' hacia adelante")
      return

    # Selecciona el rango encontrado en el editor
    self.view.sel().clear()
    self.view.sel().add(sublime.Region(start_pos, end_pos))
    myvar = 2
    select_mode = 1

class StartWordSelectorCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        view = self.view
        current_sel = view.sel()[0]
        original_line_region = view.line(current_sel)
        original_line_text = view.substr(original_line_region)
        line_start = original_line_region.a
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

class TerminalSublimeCommand(sublime_plugin.WindowCommand):

    def run(self):
        view = self.window.active_view()
        self.set_data = 1
        self.titulo = "terminal"
        self.mode_edit = 0
        
        # Obtenemos el directorio actual (archivo abierto o home)
        if view and view.file_name():
            start_dir = os.path.dirname(view.file_name())
        else:
            start_dir = os.path.expanduser("~")
        
        # Verificamos si la pestaña activa ya es de Terminus
        is_terminus = False
        if view:
            syntax = view.settings().get("syntax", "")
            # Terminus suele usar esta sintaxis o un nombre de vista característico
            if "Terminus" in syntax or view.name() == "Terminus":
                is_terminus = True

        if is_terminus:
            # Si ya estamos en Terminus, no abrimos otra pestaña, 
            # simplemente ejecutamos directamente el prompt o la acción que necesites
            self.show_prompt()
        else:
            # 1. Si no estamos en Terminus, lo abrimos en segundo plano para que no robe el foco
            self.window.run_command("terminus_open", {
                "cwd": start_dir,
                "focus": False
            })
            
            # 2. Esperar 1 segundo para que cargue Terminus y lanzar el input
            sublime.set_timeout(self.show_prompt, 1000)

    def show_prompt(self):
        global enter_mode 
        # Mostramos el input panel
        enter_mode = 2
        self.window.show_input_panel(
            f"{self.titulo} :",
            "",
            self.on_done,
            self.on_change,
            None
        )

    def on_done(self, text):
        pass
    def run_cmd(self, cmdx):
        self.window.run_command("terminus_send_string", {
            "string": cmdx + "\n"
        })    
    def on_change(self, text):
        global enter_mode
        if "¿" in text  : 
            clean_text = text.replace("¿" , "")
            self.titulo = "terminal"
            self.run_cmd(clean_text)
            sublime.set_timeout(self.show_prompt, 10)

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


class ExplorerFilesCommand(sublime_plugin.WindowCommand):
    def run(self):
        global myvar, acept_input
        myvar = 0
        acept_input = 1
        self.current_view = self.window
        self.current_folder = os.path.dirname(self.current_view.active_view().file_name())

        # Inicializar el modo por defecto si no existe
        if not hasattr(self, 'edit_mode'):
            self.edit_mode = 1  # 1: Open, 2: Rename, 3: Delete, 4: New

        # 2. Escanear la carpeta actual (carpetas y archivos)
        try:
            folder_entries = os.listdir(self.current_folder)
        except Exception as e:
            sublime.error_message(f"No se pudo leer la carpeta:\n{str(e)}")
            return

        # Separar y ordenar carpetas y archivos para una mejor visualización
        folders = []
        files = []
        for entry in folder_entries:
            full_path = os.path.join(self.current_folder, entry)
            if os.path.isdir(full_path):
                folders.append(full_path)
            elif os.path.isfile(full_path):
                files.append(full_path)

        # Guardamos los elementos combinados (primero carpetas, luego archivos)
        self.entries_in_folder = folders + files

        # 3. Construir los items del panel
        items = []
        
        # Traducir el modo actual para mostrarlo en la etiqueta
        modos_texto = {1: "OPEN", 2: "RENAME", 3: "ELIMINAR", 4: "NUEVO FILE/CARPETA" , 5: "Open System"}
        modo_actual = modos_texto.get(self.edit_mode, "OPEN")

        # Si el modo activo es 4 al iniciar el comando, abrimos el input directo en lugar de mostrar la lista
        if self.edit_mode == 4:
            self.prompt_new_item()
            return

        # 1. Opción para retroceder de nivel (..) al INICIO si existe
        parent_folder = os.path.dirname(self.current_folder)
        can_go_back = parent_folder != self.current_folder
        self.has_parent_option = can_go_back
        
        if can_go_back:
            items.append(sublime.QuickPanelItem(
                trigger="..",
                details=f"Directorio superior: {self.current_folder}",
                annotation="CARPETA PADRE"
            ))

        # 2. Llenar con las carpetas
        for f in folders:
            name = os.path.basename(f) + "/"
            items.append(sublime.QuickPanelItem(
                trigger=name,
                details=f"Modo activo: {modo_actual}",
                annotation="Carpeta"
            ))

        # 3. Llenar con los archivos
        for f in files:
            name = os.path.basename(f)
            items.append(sublime.QuickPanelItem(
                trigger=name,
                details=f"Modo activo: {modo_actual}",
                annotation="Archivo"
            ))

        # 4. Opción de configuración (./) al FINAL
        items.append(sublime.QuickPanelItem(
            trigger="./",
            details=f"Modo actual: [{modo_actual}]. Click aquí para cambiar de acción.",
            annotation="CONFIG"
        ))

        # Mostrar el Quick Panel principal
        self.window.show_quick_panel(items, self.on_done)
    def prompt_new_item(self):
        """Método auxiliar para lanzar directamente el input de creación"""
        def al_change (nombre_item) : 
            if nombre_item[-1] == " ":
                clear_name = nombre_item.rstrip()
                print(f"name : {clear_name}")                
                al_crear(clear_name)
        def al_crear(nombre_item):
            if not nombre_item:
                return
            
            nueva_ruta = os.path.join(self.current_folder, nombre_item)
            try:
                if nombre_item.endswith("/"):
                    os.makedirs(nueva_ruta, exist_ok=True)
                    sublime.status_message(f"Carpeta creada: {nombre_item}")
                else:
                    with open(nueva_ruta, "w", encoding="utf-8") as f:
                        f.write("")
                    sublime.status_message(f"Archivo creado: {nombre_item}")
                    self.window.open_file(nueva_ruta)
                
                self.edit_mode = 1 
                self.current_view.run_command("hide_panel", {"cancel": True})            
                
            except Exception as e:
                sublime.error_message(f"Error al crear: {e}")

        # Abrimos el input panel y guardamos su referencia
        self.input_view = self.window.show_input_panel(
            "Nuevo archivo (añade '/' al final para carpetas):", 
            "", 
            al_crear, 
            al_change,
            None # Si presiona Escape, regresa a la lista
        )
    def on_done(self, index):
        if index == -1:
            return  
        
        total_items_count = (1 if self.has_parent_option else 0) + len(self.entries_in_folder) + 1
        if index == total_items_count - 1:
            opciones_edicion = ["1. Open", "2. Rename", "3. Eliminar", "4. New File/Carpeta", "5. open System"]
            self.window.show_quick_panel(opciones_edicion, self.edit_switch)
            return

        if self.has_parent_option and index == 0:
            self.current_folder = os.path.dirname(self.current_folder)
            self.run() 
            return

        offset = 1 if self.has_parent_option else 0
        entry_index = index - offset
        
        selected_item = self.entries_in_folder[entry_index]
        is_directory = os.path.isdir(selected_item)

        # ----------------------------------------------------
        # EJECUCIÓN DE LOS MODOS DE EDICIÓN
        # ----------------------------------------------------
        if self.edit_mode == 1:
            if is_directory:
                self.current_folder = selected_item
                self.run()
            else:
                if os.path.exists(selected_item):
                    self.window.open_file(selected_item)
                else:
                    sublime.error_message("El archivo ya no existe.")

        elif self.edit_mode == 2:
            def al_cambio(nuevo_nombre):
                if nuevo_nombre.endswith(" "):
                    clean_name = nuevo_nombre.replace(" " , "")
                    al_renombrar(clean_name)
                    self.input_view.window().run_command("hide_panel", {"cancel": True})
            def al_renombrar(nuevo_nombre):
                if nuevo_nombre:
                    nueva_ruta = os.path.join(self.current_folder, nuevo_nombre)
                    try:
                        os.rename(selected_item, nueva_ruta)
                        sublime.status_message(f"Elemento renombrado a: {nuevo_nombre}")
                        self.run()
                    except Exception as e:
                        sublime.error_message(f"Error al renombrar: {e}")

            tipo_str = "carpeta" if is_directory else "archivo"
            self.input_view = self.window.show_input_panel(f"Nuevo nombre para el {tipo_str}:", os.path.basename(selected_item), al_renombrar, al_cambio, None)

        elif self.edit_mode == 3:
            nombre_base = os.path.basename(selected_item)
            tipo_str = "la carpeta y su contenido" if is_directory else "el archivo"
            confirmar = sublime.ok_cancel_dialog(f"¿Seguro que deseas eliminar {tipo_str} '{nombre_base}'?", "Eliminar")
            if confirmar:
                try:
                    if is_directory:
                        shutil.rmtree(selected_item)
                    else:
                        os.remove(selected_item)
                    sublime.status_message("Elemento eliminado.")
                    self.run()
                except Exception as e:
                    sublime.error_message(f"Error al eliminar: {e}")

        elif self.edit_mode == 4:
            # Se maneja directamente con prompt_new_item()
            pass
        elif self.edit_mode == 5:
            print("----")
            print("open-system")
            print(selected_item)
            self.edit_mode = 1
            filename = selected_item

            if not filename:
              sublime.message_dialog(
                  "El archivo actual no está guardado en el disco."
              )
              return

            try:
              if sys.platform == "win32":
                os.startfile(filename)
              elif sys.platform == "darwin":  # macOS
                subprocess.run(["open", filename])
              else:  # Linux
                subprocess.run(["xdg-open", filename])
            except Exception as e:
              sublime.error_message(f"No se pudo abrir el archivo:\n{str(e)}")


    def edit_switch(self, index):
        if index == -1:
            self.run()
            return

        self.edit_mode = index + 1
        # Si selecciona la opción 4 (New File/Carpeta), lanzamos de inmediato el input
        if self.edit_mode == 4:
            self.prompt_new_item()
        else:
            self.run()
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
            ["gitTool", "git_explorer"],
        ]
        
        # Mostramos el menú desplegable
        self.window.show_quick_panel([opc[0] for opc in self.opciones], self.on_select)

    def on_select(self, indice):
        if indice != -1: # Si no canceló con Esc
            comando = self.opciones[indice][1]
            self.window.run_command(comando)
            self.window.active_view().run_command(comando)
            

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

class ModeOtherCommand(sublime_plugin.WindowCommand):
    def run(self):
        self.view = self.window.active_view()
        
        self.window.show_input_panel(
            "mode atajo :", 
            "", 
            None, 
            self.on_change, 
            self.on_cancel
        )

    def on_change(self, text):
        global myvar , select_mode
        #elif myvar == 5 : 
        if text == "o":
            self.window.run_command("hide_panel", {"cancel": True})
            self.view.window().run_command("sublime_pin_picker")
        elif text == " " :
            self.window.run_command("hide_panel", {"cancel": True})
            self.view.window().run_command("menu_plugins_personalizados")
        elif text == "d" :
            self.window.run_command("hide_panel", {"cancel": True})
            self.view.window().run_command(
                "run_macro_file",
                {
                    "file": "res://Packages/Default/Delete to Hard EOL.sublime-macro"
                }
            ) 
            myvar = 1
            self.window.run_command("hide_panel", {"cancel": True})
        elif text == "s" :
            self.window.run_command("hide_panel", {"cancel": True})
            self.view.run_command(
                "move_to",
                {
                    "to": "bol",
                    "extend": True
                }
            )
            myvar = 1
            self.view.window().run_command("left_delete")
        elif text == "n" :
            self.window.run_command("hide_panel", {"cancel": True})
            self.view.window().run_command("start_line")
        elif text == "m" :
            self.window.run_command("hide_panel", {"cancel": True})
            self.view.window().run_command("end_line")            
        elif text == "b" :
            self.window.run_command("hide_panel", {"cancel": True})
            self.view.window().run_command("select_all")            
            myvar = 2
            select_mode = 1
        update_status(self.view)        

    def on_cancel(self):
        pass

                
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
                
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, ",")
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("paste")
        elif myvar == 2:        
            sels = [s for s in self.view.sel()]
            self.view.sel().clear()
            for s in sels:
              pt = s.b
              line = self.view.line(pt)
              end_of_line = line.b
              self.view.insert(edit, end_of_line, "\n")
              self.view.sel().add(sublime.Region(end_of_line + 1, end_of_line + 1))
            self.view.run_command("paste")
            myvar = 1
              
        update_status(self.view)    
class ECommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "e")
            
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
            
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "()")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
        elif myvar == 1:        
            myvar = 1
        elif myvar == 2:        
            myvar = 0
            self.view.window().run_command("select_between_chars")
            
        update_status(self.view) # pp
class TCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "t")
            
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
        global myvar, context_input,select_mode,buscar_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "v")
            
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "*")
            myvar = 0    
        elif myvar == 1:        
            self.view.window().run_command("current_jump")
        elif myvar == 2 :
            for region in self.view.sel():
                if not region.empty():
                    context_input = self.view.substr(region)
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
            
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "<")
            myvar = 0    
        elif myvar == 1:        
            self.view.run_command("move_to" , {"to":"eol", "extend":False})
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
        elif myvar == 2:        
            myvar = 0
            self.view.window().run_command("terminal_sublime")
        update_status(self.view)    

class NCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar , sub_char
        global select_mode
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "n")
            
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                if sub_char == 0:
                    self.view.insert(edit, pos, ">")
                else :
                    self.view.insert(edit, pos, "``")
                    self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
                    sub_char = 0
                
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

class EnterCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar , enter_mode
        if myvar == 0 :
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": True})
            self.view.run_command("upper_case")
            self.view.run_command("move", {"by": "characters", "forward": True, "extend": False})
        elif myvar == 4 :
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
        elif myvar == 1:
            myvar = 0
            self.view.window().run_command("mode_other")
        update_status(self.view)    
        
class BCommand(sublime_plugin.TextCommand):        
    def run(self, edit):
        global myvar
        global sub_char
        if myvar == 0:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "b")
            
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
            #self.view.window().run_command("next_view")
            myvar = 0
            self.view.window().run_command("find_open_tabs")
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
            myvar = 0
            self.view.window().run_command("explorer_files")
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
            
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "''")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
        elif myvar == 1:        
            self.view.window().run_command("center_cursor_horizontal_only")
        elif myvar == 3 :
            for region in self.view.sel():
                pos = region.end()
                self.view.insert(edit,pos,"1")
        elif myvar == 2 :
            if viewport:
                sublime.set_timeout(
                    lambda:self.view.window().focus_view(viewport),100
                )
            self.view.window().run_command("hide_panel", {"cancel": True})            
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
            
        elif myvar == 4:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "?")
            self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
            myvar = 0    
        elif myvar == 1:        
            self.view.window().run_command("cmd_terminus")
        elif myvar == 2:        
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
        global myvar, enter_mode
        global buscar_mode
        enter_mode = 1        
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
class GionCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        global myvar,enter_mode
        if myvar == 1:
            myvar = 0
            self.view.window().run_command("mode_other")
        elif myvar == 2 :
            myvar = 0 
            self.view.window().run_command("menu_plugins_personalizados")
        elif myvar == 0 and enter_mode == 2:
            for region in self.view.sel():    
                pos = region.end()
                self.view.insert(edit, pos, "¿")
        elif myvar == 0 and enter_mode == 1:
            self.view.window().run_command("auto_complete")
            enter_mode = 3
        elif myvar == 0 and enter_mode == 3:
            self.view.run_command("commit_completion")
            enter_mode = 1
            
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
