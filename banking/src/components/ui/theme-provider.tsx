import { useFrappePostCall } from "frappe-react-sdk"
import { createContext, useContext, useEffect, useState } from "react"
//// Neoffice — added: light or dark is the choice made in the menu, the same for every application (lib/colorMode.ts)
import { isDark, onColorModeChange, readColorMode, writeColorMode } from "@/lib/colorMode"

const chosenTheme = (): Theme => ({ automatic: "Automatic", light: "Light", dark: "Dark" } as const)[readColorMode()]

type Theme = "Dark" | "Light" | "Automatic"

type ThemeProviderProps = {
    children: React.ReactNode
    defaultTheme?: Theme
}

type ThemeProviderState = {
    /** Theme value selected by the user - Light, Dark, Automatic */
    theme: Theme
    setTheme: (theme: Theme) => void,
    /** Resolved theme value - used to apply the theme to the UI - this resolves "Automatic" to "Light" or "Dark" based on the system preference */
    themeValue: "Light" | "Dark"
}

const initialState: ThemeProviderState = {
    theme: "Light",
    setTheme: () => null,
    themeValue: "Light",
}

const ThemeProviderContext = createContext<ThemeProviderState>(initialState)

export function ThemeProvider({
    children,
    //// Neoffice — still received, no longer read (see chosenTheme)
    // eslint-disable-next-line @typescript-eslint/no-unused-vars
    defaultTheme: _deskTheme = "Light",
    ...props
}: ThemeProviderProps) {
    //// Neoffice — was `defaultTheme` (the user's desk_theme as the page opened), deaf to a change made in the menu
    const [theme, setTheme] = useState<Theme>(chosenTheme)
    const [themeValue, setThemeValue] = useState<"Light" | "Dark">(isDark() ? "Dark" : "Light")

    //// Neoffice — was frappe's switch_theme, which leaves the person's cached boot as it was: the choice was lost at the next
    //// page. This is the method our menu saves the same choice with.
    const { call: switchTheme } = useFrappePostCall('neoffice_theme.boot_override.set_user_ui_pref')

    //// Neoffice — replaces upstream's effect, which applied its own choice and followed the system alone: the menu decides,
    //// here and in the desk around a frame.
    useEffect(() => {
        const follow = () => {
            const dark = isDark()
            const root = window.document.documentElement
            root.classList.remove("light", "dark")
            root.classList.add(dark ? "dark" : "light") //// Neoffice — what the menu says
            setTheme(chosenTheme())
            setThemeValue(dark ? "Dark" : "Light")
        }
        follow()
        return onColorModeChange(follow) //// Neoffice — and each time it changes
    }, [])

    const value = {
        theme,
        themeValue,
        setTheme: (theme: Theme) => {
            switchTheme({
                field: "desk_theme", //// Neoffice — the names our method takes
                value: theme,
            }).then(() => {
                setTheme(theme)
            })
            setTheme(theme)
            //// Neoffice — chosen here, it is chosen for the menu and every application
            writeColorMode(({ Automatic: "automatic", Light: "light", Dark: "dark" } as const)[theme])
        },
    }

    return (
        <ThemeProviderContext.Provider {...props} value={value}>
            {children}
        </ThemeProviderContext.Provider>
    )
}

export const useTheme = () => {
    const context = useContext(ThemeProviderContext)

    if (context === undefined)
        throw new Error("useTheme must be used within a ThemeProvider")

    return context
}