import { Button } from '@/components/ui/button'
import { Dialog, DialogTrigger } from '@/components/ui/dialog'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import _ from '@/lib/translate'
import { SettingsIcon, ZapIcon } from 'lucide-react' //// Neoffice — ZapIcon: RulesButton
import { useState } from 'react'
import { useHotkeys } from 'react-hotkeys-hook'
import SettingsDialogContent from './SettingsDialogContent'

const Settings = () => {
	const [isOpen, setIsOpen] = useState(false)

	useHotkeys('shift+meta+g', () => {
		setIsOpen(x => !x)
	}, {
		enabled: true,
		preventDefault: true,
		enableOnFormTags: false
	})

	return (
		<Dialog open={isOpen} onOpenChange={setIsOpen}>
			<Tooltip>
				<TooltipTrigger asChild>
					<DialogTrigger asChild>
						<Button variant={'outline'} isIconButton size='md' aria-label={_("Settings")}>
							<SettingsIcon />
						</Button>
					</DialogTrigger>
				</TooltipTrigger>
				<TooltipContent>
					{_("Settings")}
				</TooltipContent>
			</Tooltip>
			{isOpen && (
				<SettingsDialogContent onClose={() => setIsOpen(false)} />
			)}
		</Dialog>
	)
}

//// Neoffice — added: the rules had a button of their own on our screen, beside the settings. It opens the same window, on the rules.
export const RulesButton = () => {
	const [isOpen, setIsOpen] = useState(false)

	return (
		<Dialog open={isOpen} onOpenChange={setIsOpen}>
			<Tooltip>
				<TooltipTrigger asChild>
					<DialogTrigger asChild>
						<Button variant={'outline'} isIconButton size='md' aria-label={_("Matching Rules")}>
							<ZapIcon />
						</Button>
					</DialogTrigger>
				</TooltipTrigger>
				<TooltipContent>
					{_("Matching Rules")}
				</TooltipContent>
			</Tooltip>
			{isOpen && (
				<SettingsDialogContent page="rules" onClose={() => setIsOpen(false)} />
			)}
		</Dialog>
	)
}

export default Settings
