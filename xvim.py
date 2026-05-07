import sublime
import sublime_plugin
import string

myvar = 1  # variable global
start_line = 1  # variable global
buscar_mode = 1
viewport = 1
busca_view = 1
sub_char = 0
def update_status(view):
	"""Actualiza la barra de estado permanentemente."""
	if view:
		view.set_status("myvar_status", f"MODE = {myvar}")


class JumpToMatchCommand(sublime_plugin.WindowCommand):
	def run(self):
		self.view = self.window.active_view()
		self.phantom_set = sublime.PhantomSet(self.view, "jump_labels")
		self.matches = []
		self.labels = string.ascii_lowercase # a-z
		
		# Abrir el input panel
		self.window.show_input_panel(
			"Buscar y Saltar:", 
			"", 
			None, 
			self.on_change, 
			self.on_cancel
		)

	def on_change(self, text):
		if not text:
			self.phantom_set.update([])
			return

		# Si ya activamos el espacio y el usuario escribe una letra extra
		if " " in text:
			parts = text.split(" ")
			search_query = parts[0]
			jump_char = parts[1] if len(parts) > 1 else ""

			if jump_char:
				# Buscar si la letra coincide con una etiqueta
				for label, pos in self.matches:
					if jump_char.lower() == label:
						# 1. Mover el cursor
						self.view.sel().clear()
						self.view.sel().add(sublime.Region(pos, pos))
						self.view.show(pos)
						
						# 2. Cerrar el panel y limpiar
						self.window.run_command("hide_panel", {"cancel": True})
						return

			# Si solo hay espacio pero no letra, renderizar etiquetas
			self.render_labels(search_query)
		else:
			# Resaltado normal mientras escribe la palabra
			regions = self.view.find_all(text, sublime.IGNORECASE)
			self.view.add_regions("jump_search", regions, "comment", "", sublime.DRAW_NO_FILL)
			self.phantom_set.update([])
	def render_labels(self, query):
		regions = self.view.find_all(query, sublime.IGNORECASE)
		phantoms = []
		self.matches = []

		for i, region in enumerate(regions):
			if i >= len(self.labels): break
			
			label = self.labels[i]
			self.matches.append((label, region.begin()))
			
			# Crear el HTML para el Phantom (estilo "ghost")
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

class JumpToLetterHandler(sublime_plugin.EventListener):
	def on_modified(self, view):
		# Lógica para detectar si se escribió la letra de salto en el input panel
		# Nota: En una implementación avanzada, podrías interceptar el comando 
		# 'insert' específicamente para el input_panel.
		pass
class JumpToLineCommand(sublime_plugin.WindowCommand):
	def run(self):
		self.view = self.window.active_view()
		self.phantom_set = sublime.PhantomSet(self.view, "jump_line_labels")
		self.line_map = {}
		# Usamos a-z y A-Z para cubrir hasta 52 líneas visibles
		self.labels = string.ascii_lowercase + string.ascii_uppercase
		
		self.render_labels()
		
		# El panel de entrada para una sola letra
		self.window.show_input_panel(
			"Saltar a línea (letra):", 
			"", 
			self.on_done, 
			self.on_change, 
			self.on_cancel
		)

	def render_labels(self):
		visible_region = self.view.visible_region()
		lines = self.view.lines(visible_region)
		
		phantoms = []
		self.line_map = {}

		for i, line in enumerate(lines):
			if i >= len(self.labels): break
			
			label = self.labels[i]
			self.line_map[label] = line.begin()
			
			# Un estilo visual distinto (Verde para diferenciar de la selección de rango)
			html = f"""
				<body id="jump-line">
					<style>
						.label {{
							background-color: #98c379;
							color: #282c34;
							font-weight: bold;
							padding: 0 4px;
							border-radius: 2px;
							margin-right: 8px;
						}}
					</style>
					<span class="label">{label}</span>
				</body>
			"""
			phantoms.append(sublime.Phantom(sublime.Region(line.begin(), line.begin()), html, sublime.LAYOUT_INLINE))
		
		self.phantom_set.update(phantoms)

	def on_change(self, text):
		# Si el usuario escribe la letra, podemos saltar instantáneamente sin presionar Enter
		if len(text) == 1 and text in self.line_map:
			self.on_done(text)
			self.window.run_command("hide_panel")

	def on_done(self, text):
		self.phantom_set.update([])
		if text in self.line_map:
			pos = self.line_map[text]
			self.view.sel().clear()
			self.view.sel().add(sublime.Region(pos, pos))
			self.view.show_at_center(pos)

	def on_cancel(self):
		self.phantom_set.update([])
		
class RangeSelectCommand(sublime_plugin.WindowCommand):
	def run(self):
		self.view = self.window.active_view()
		if not self.view:
			return

		# Inicializar el set de Phantoms
		self.phantom_set = sublime.PhantomSet(self.view, "range_labels")
		self.line_map = {}
		# a-z + A-Z (52 etiquetas posibles)
		self.labels = string.ascii_lowercase + string.ascii_uppercase
		
		self.render_labels()
		
		# Abrir panel de entrada
		self.window.show_input_panel(
			"Seleccionar rango (2 letras):", 
			"", 
			self.on_done, 
			self.on_change, 
			self.on_cancel
		)

	def render_labels(self):
		# Solo etiquetamos lo que el usuario ve en pantalla
		visible_region = self.view.visible_region()
		lines = self.view.lines(visible_region)
		
		phantoms = []
		self.line_map = {}

		for i, line in enumerate(lines):
			if i >= len(self.labels): 
				break
			
			label = self.labels[i]
			# Guardamos la región completa de la línea para la selección posterior
			self.line_map[label] = line
			
			html = f"""
				<body id="range-label">
					<style>
						.label {{
							background-color: #e06c75;
							color: #ffffff;
							font-weight: bold;
							padding: 0 3px;
							border-radius: 2px;
							margin-right: 10px;
						}}
					</style>
					<span class="label">{label}</span>
				</body>
			"""
			# El phantom se posiciona al inicio de la línea (LAYOUT_INLINE)
			phantoms.append(sublime.Phantom(
				sublime.Region(line.begin(), line.begin()), 
				html, 
				sublime.LAYOUT_INLINE
			))
		
		self.phantom_set.update(phantoms)

	def on_change(self, text):
		# Limpiar espacios en blanco
		input_text = text.strip()

		# Disparo automático al tener 2 caracteres
		if len(input_text) == 2:
			start_char = input_text[0]
			end_char = input_text[1]

			if start_char in self.line_map and end_char in self.line_map:
				start_line = self.line_map[start_char]
				end_line = self.line_map[end_char]
				
				# Determinamos el inicio y el fin del rango
				# Esto permite seleccionar de arriba a abajo o viceversa
				point_a = min(start_line.begin(), end_line.begin())
				point_b = max(start_line.end(), end_line.end())
				
				combined_region = sublime.Region(point_a, point_b)
				
				# Ejecutar selección y scroll
				self.view.sel().clear()
				self.view.sel().add(combined_region)
				self.view.show(combined_region)
				
				# Cerramos el panel. El flag "cancel": True evita que se llame a on_done
				self.window.run_command("hide_panel", {"cancel": True})
				self.clean_up()

	def on_done(self, text):
		self.clean_up()

	def on_cancel(self):
		self.clean_up()

	def clean_up(self):
		# Eliminar los phantoms visuales de la vista
		if hasattr(self, 'phantom_set'):
			self.phantom_set.update([])
class GCommand(sublime_plugin.TextCommand):
	def run(self, edit):
		global myvar
		if myvar == 0 :
			for region in self.view.sel():
				pos = region.end()
				self.view.insert(edit, pos, "g")
		elif myvar == 4:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "{}")
			self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
			myvar = 0    

			self.view.window().run_command("auto_complete")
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
		elif myvar == 1:        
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
			self.view.run_command("save")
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
			self.view.run_command("save")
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
			self.view.run_command("save")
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
		elif myvar == 1:        
			self.view.run_command("save")
		update_status(self.view)    
class ICommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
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
			self.view.run_command("save")
		update_status(self.view)    

class VCommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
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
			self.view.run_command("save")
		update_status(self.view)    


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
		elif myvar == 1:        
			self.view.run_command("save")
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
			self.view.run_command("save")
		update_status(self.view)    


class FCommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
		global buscar_view 
		global buscar_mode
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
		elif myvar == 1:        
			viewport  = self.view.window()
			self.view.window().run_command("show_panel", {
			"panel": "find",
			"reverse": False
			})
			buscar_view = self.view.window()
			myvar = 0
			buscar_mode = 2

		update_status(self.view)    


class CCommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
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
			self.view.run_command("save")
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
			self.view.run_command("save")
		update_status(self.view)    


class XCommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
		if myvar == 0:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "x")
			self.view.window().run_command("auto_complete")
		elif myvar == 4:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "&")
			myvar = 0    
		elif myvar == 1:        
			self.view.run_command("run_macro_file", {"file": "res://Packages/Default/Delete Line.sublime-macro"})
		update_status(self.view)    


class NCommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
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
			self.view.run_command("save")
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
		elif myvar == 4:
			sub_char = 1
		elif myvar == 1:        
			self.view.run_command("save")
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
			self.view.run_command("save")
		update_status(self.view)    


class UCommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
		global sub_char
		if myvar == 0:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "u")
			self.view.window().run_command("auto_complete")
		elif myvar == 4:
			for region in self.view.sel():    
				pos = region.end()
				if sub_char == 0:
					self.view.insert(edit, pos, ";")
				else :
					self.view.insert(edit, pos, "\\")
					sub_char = 0
			myvar = 0    
		
		elif myvar == 1:        
		 self.view.run_command("copy")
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
		elif myvar == 4:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "[]")
			self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
			myvar = 0    
		elif myvar == 1:        
			self.view.run_command("move", {"by": "lines", "forward": False})
		update_status(self.view)    


class JCommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
		global buscar_mode 
		global sub_char
		if myvar == 0:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "j")
			self.view.window().run_command("auto_complete")
		elif myvar == 4:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "``")
			self.view.run_command("move", {"by": "characters", "forward": False, "extend": False})
			myvar = 0    
		elif myvar == 1:        
			viewport  = self.view.window()
			self.view.window().run_command("show_panel", {
			"panel": "find",
			"reverse": False
			})
			myvar = 0
			buscar_mode = 2

		update_status(self.view)    
class BackCommand(sublime_plugin.TextCommand):
	def run(self, edit):
		global myvar
		global buscar_mode
		if myvar == 0:
			view = self.view

			for region in view.sel():
				pos = region.begin()

				# Nada que borrar si estás al inicio del archivo
				if pos == 0:
					continue

				# Borrar el carácter a la izquierda
				erase_region = sublime.Region(pos - 1, pos)
				view.erase(edit, erase_region)
		elif myvar == 1 and buscar_mode == 3:
		    self.view.window().run_command("find_next")
		
class KCommand(sublime_plugin.TextCommand):        

	def run(self, edit):
		global myvar
		global sub_char
		if myvar == 0:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "k")
			self.view.window().run_command("auto_complete")
		elif myvar == 4:
			for region in self.view.sel():    
				pos = region.end()
				self.view.insert(edit, pos, "_")
			myvar = 0    
		elif myvar == 1:        
			self.view.run_command("save")
		update_status(self.view)    

class LCommand(sublime_plugin.TextCommand):        
	def run(self, edit):
		global myvar
		global sub_char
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
			self.view.run_command("save")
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
		global myvar
		global sub_char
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
			self.view.run_command("save")
		update_status(self.view)    

class SpaceCommand(sublime_plugin.TextCommand):
	def run(self, edit):
		global myvar
		global buscar_mode
		new_sel = []
		if myvar == 0 and buscar_mode == 1:
			for region in self.view.sel():
				pos = region.end()
				self.view.insert(edit, pos, " ")
		elif myvar == 0 and buscar_mode == 2 :
			self.view.window().run_command("hide_panel", {"cancel": True})
			myvar = 1
			buscar_mode = 3
		elif myvar == 1 and buscar_mode == 3 :	
			self.view.window().run_command("find_prev")

		elif myvar == 4:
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
				
			self.view.run_command("move", {"by": "lines", "forward": True, "extend": False})                
		update_status(self.view)        

class TabCommand(sublime_plugin.TextCommand):
	def run(self,edit):
		global myvar
		if myvar == 0:
			myvar = 4
		update_status(self.view)
class ToggleMyvarCommand(sublime_plugin.TextCommand):
	def run(self, edit):
		global myvar
		global buscar_mode
		global viewport

		if myvar == 0 and buscar_mode==1:
			myvar = 1

		elif myvar == -2:
			# Cierra el panel de búsqueda
			self.view.run_command("move", {"by": "characters", "forward": True})
			myvar = 1
		else:
			myvar = 1
			buscar_mode=1
             
		window = sublime.active_window()
		view = window.active_view() if window else None
		update_status(view)
class EnterCommand(sublime_plugin.TextCommand):
	def run(self, edit):
		global myvar
		if myvar == 1 :
			myvar=0
			# Inserta 's'
		elif myvar == 0:
			self.view.run_command("commit_completion")
		update_status(self.view)

